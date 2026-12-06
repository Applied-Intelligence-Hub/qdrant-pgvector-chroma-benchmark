"""
Latência detalhada: Qdrant | L2 ou Cosseno

Usa a coleção disk_test_<metrica> (1M vetores, m=16, ef_search=64). Faz
REPLICAS execuções, cada uma com reinício do contentor, aquecimento com
WARMUP_N vetores da base (semente fixa) e as 10 000 consultas do SIFT1M em
sequência. O protocolo é o mesmo nos três scripts de latência: se mudar algum
valor da secção Protocolo comum, mudar também nos outros dois.

Ligação ao servidor: o qdrant-client desliga o keep-alive quando o anfitrião é
localhost ou 127.0.0.1 (httpx.Limits(max_keepalive_connections=0)), pelo que
cada consulta abre uma ligação TCP nova. É assim que correu o ensaio da tese.
Com --keepalive, o cliente é criado com
limits=httpx.Limits(max_keepalive_connections=20) e reutiliza as ligações, como
os pedidos HTTP diretos (requests.Session) do diagnostico_qdrant.py. Os ficheiros
de saída levam o sufixo _keepalive, para não substituir os do ensaio da tese.
Com --sufixo, a configuração por omissão pode ser medida de novo (controlo na
mesma sessão) sem substituir esses ficheiros.

Em cada réplica, o script indica também a percentagem de consultas no nível lento
(> 3 ms) e o número de ligações TCP ao porto 6333 em TIME-WAIT no início e no fim.

Uso: python latencia_qdrant.py --metric l2
     python latencia_qdrant.py --metric l2 --keepalive
     python latencia_qdrant.py --metric l2 --sufixo _controlo
"""
import argparse
import csv
import subprocess
import time

import httpx
from qdrant_client import QdrantClient
from qdrant_client.models import CollectionStatus, SearchParams
import numpy as np
from scipy.stats import kurtosis, skew

# --- Protocolo comum ---

QUERIES_FILE = "sift/sift_query.npy"
BASE_FILE = "sift/subsets/sift_base_1000000.npy"
NUM_QUERIES = 10_000
WARMUP_N = 5_000
REPLICAS = 5
EF_SEARCH = 64
SEED = 42
PERCENTIS = [10, 25, 50, 75, 90, 95, 99, 99.9]


def normalizar(x):
    n = np.linalg.norm(x, axis=1, keepdims=True)
    n[n == 0] = 1
    return x / n


def carregar_consultas(metric):
    """Consultas medidas e vetores de aquecimento (distintos das consultas)."""
    q = np.load(QUERIES_FILE)[:NUM_QUERIES].astype(np.float32)
    base = np.load(BASE_FILE, mmap_mode="r")
    idx = np.random.default_rng(SEED).choice(base.shape[0], WARMUP_N, replace=False)
    w = np.asarray(base[np.sort(idx)], dtype=np.float32)
    if metric == "cosine":
        q, w = normalizar(q), normalizar(w)
    return q.tolist(), w.tolist()


def reiniciar(container, esperar_pronto, timeout=600):
    subprocess.run(["docker", "restart", container], check=True, capture_output=True)
    t0 = time.perf_counter()
    while True:
        try:
            if esperar_pronto():
                return time.perf_counter() - t0
        except Exception:
            pass
        if time.perf_counter() - t0 > timeout:
            raise TimeoutError(f"{container} não ficou pronto após o reinício.")
        time.sleep(1)


def medir(consultar, queries, warmup, motor, metric, replica):
    print(f"[{motor} {metric}] réplica {replica}: aquecimento ({len(warmup)} vetores)...", flush=True)
    for w in warmup:
        consultar(w)
    print(f"[{motor} {metric}] réplica {replica}: a medir {len(queries)} consultas...", flush=True)
    lat = []
    for q in queries:
        t0 = time.perf_counter()
        consultar(q)
        lat.append((time.perf_counter() - t0) * 1000)
    return np.array(lat)


def guardar(motor, metric, resultados, sufixo=""):
    """resultados: lista de arrays (uma por réplica)."""
    bruto = f"latencias_{motor.lower()}_{metric}{sufixo}.csv"
    resumo = f"latencias_{motor.lower()}_{metric}{sufixo}_resumo.csv"
    with open(bruto, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Replica", "Query_ID", "Latency_ms"])
        for r, lat in enumerate(resultados, start=1):
            for i, v in enumerate(lat, start=1):
                w.writerow([r, i, round(float(v), 4)])
    with open(resumo, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Motor", "Metrica", "Replica"] + [f"p{p}".replace(".", "_") for p in PERCENTIS]
                   + ["Max", "Skewness", "Kurtosis"])
        for r, lat in enumerate(resultados, start=1):
            p = np.percentile(lat, PERCENTIS)
            w.writerow([motor, metric, r] + [f"{x:.4f}" for x in p]
                       + [f"{lat.max():.4f}", f"{skew(lat):.4f}", f"{kurtosis(lat):.4f}"])
    print(f"\nFeito -> {bruto} e {resumo}")
    p50 = [np.percentile(l, 50) for l in resultados]
    p99 = [np.percentile(l, 99) for l in resultados]
    print(f"p50 por réplica: {', '.join(f'{x:.2f}' for x in p50)} ms")
    print(f"p99 por réplica: {', '.join(f'{x:.2f}' for x in p99)} ms")
# ---

p = argparse.ArgumentParser()
p.add_argument("--metric", choices=["l2", "cosine"], required=True)
p.add_argument("--keepalive", action="store_true",
               help="reutilizar as ligações (limits=httpx.Limits(max_keepalive_connections=20))")
p.add_argument("--sufixo", default=None,
               help="sufixo dos ficheiros de saída (por omissão: nenhum, ou _keepalive com --keepalive)")
args = p.parse_args()
metric = args.metric
SUFIXO = args.sufixo if args.sufixo is not None else ("_keepalive" if args.keepalive else "")
COLLECTION = f"disk_test_{metric}"
queries, warmup = carregar_consultas(metric)
if args.keepalive:
    client = QdrantClient(host="localhost", port=6333, timeout=120,
                          limits=httpx.Limits(max_keepalive_connections=20))
else:
    client = QdrantClient(host="localhost", port=6333, timeout=120)
print(f"Ligação: limits = {client._client._rest_args.get('limits')}", flush=True)


def time_wait():
    """Ligações TCP ao porto 6333 em TIME-WAIT (None se o ss não estiver disponível)."""
    try:
        r = subprocess.run(["ss", "-Htan", "state", "time-wait", "( dport = :6333 )"],
                           capture_output=True, text=True, check=True)
        return len([l for l in r.stdout.splitlines() if l.strip()])
    except Exception:
        return None


def pronto():
    info = client.get_collection(COLLECTION)
    return (info.status == CollectionStatus.GREEN and info.points_count == 1_000_000
            and (info.indexed_vectors_count or 0) >= info.points_count)


def consultar(v):
    client.search(collection_name=COLLECTION, query_vector=v, limit=10,
                  search_params=SearchParams(hnsw_ef=EF_SEARCH))


if not pronto():
    raise SystemExit(f"A coleção {COLLECTION} não existe, não tem 1M pontos ou não está indexada.")

resultados = []
for r in range(1, REPLICAS + 1):
    t = reiniciar("qdrant", pronto)
    print(f"[Qdrant {metric}] réplica {r}: contentor pronto após {t:.0f} s", flush=True)
    tw0 = time_wait()
    lat = medir(consultar, queries, warmup, "Qdrant", metric, r)
    tw1 = time_wait()
    print(f"  p50 {np.percentile(lat, 50):.2f} ms | p95 {np.percentile(lat, 95):.2f} ms | "
          f"> 3 ms: {np.mean(lat > 3) * 100:.1f}% | TIME-WAIT no início {tw0}, no fim {tw1}", flush=True)
    resultados.append(lat)
guardar("Qdrant", metric, resultados, SUFIXO)
