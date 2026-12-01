"""
Estimativa do tempo de pesquisa no servidor a partir de um pedido vazio.

O ChromaDB não devolve o tempo de pesquisa na resposta. Este script estima-o
pela diferença entre a latência de uma consulta e a de um pedido que não faz
pesquisa (pedido vazio), ambos por pedidos HTTP diretos, na mesma sessão e
alternados, para que os dois passem pelas mesmas condições. O pedido vazio paga
o cliente, o transporte e o servidor HTTP, mas não a pesquisa; a diferença
inclui, além da pesquisa, a leitura do pedido (o vetor) e a preparação dos 10
resultados, pelo que é uma estimativa por excesso.

No Qdrant, o mesmo método é comparado com o tempo de pesquisa que o próprio
servidor devolve (campo "time"), o que permite validar a estimativa.

  Qdrant:   consulta POST /collections/<c>/points/search (hnsw_ef = 64)
            pedido vazio GET /  (devolve a versão do servidor)
  ChromaDB: consulta POST /api/v2/.../collections/<id>/query (n_results = 10,
            include = metadatas, documents, distances, como no ensaio HTTP de concorrência)
            pedido vazio GET /api/v2/heartbeat
  pgvector: consulta SELECT ... ORDER BY embedding <op> %s::vector LIMIT 10 (psycopg2,
            hnsw.ef_search = 64), como no diagnostico_pgvector_servidor.py
            pedido vazio SELECT 1
            tempo no servidor de cada consulta: log_min_duration_statement = 0 na
            sessão (o mesmo registo do diagnostico_pgvector_servidor.py), para validar o método
            também neste motor

No pgvector usa o contentor da configuração por omissão (pgvector, porta 5432).

Protocolo da latência detalhada: coleção disk_test_<metrica> (1M, m = 16,
ef_search = 64), reinício do contentor em cada réplica, aquecimento com 5 000
vetores da base e 10 000 consultas, cada uma precedida de um pedido vazio.

Saída: diagnostico_pedido_vazio_<motor>_<metrica>.csv (uma linha por consulta)

Uso: python diagnostico_pedido_vazio.py --motor qdrant --metric l2
     python diagnostico_pedido_vazio.py --motor chromadb --metric l2
     python diagnostico_pedido_vazio.py --motor pgvector --metric l2
"""
import argparse
import csv
import re
import subprocess
import time
import uuid

import numpy as np
import requests

p = argparse.ArgumentParser()
p.add_argument("--motor", choices=["qdrant", "chromadb", "pgvector"], required=True)
p.add_argument("--metric", choices=["l2", "cosine"], required=True)
p.add_argument("--replicas", type=int, default=3)
args = p.parse_args()

COLLECTION = f"disk_test_{args.metric}"
WARMUP_N, EF_SEARCH, SEED, N_QUERIES = 5_000, 64, 42, 10_000
CSV_FILE = f"diagnostico_pedido_vazio_{args.motor}_{args.metric}.csv"

queries = np.load("sift/sift_query.npy")[:N_QUERIES].astype(np.float32)
base = np.load("sift/subsets/sift_base_1000000.npy", mmap_mode="r")
idx = np.random.default_rng(SEED).choice(base.shape[0], WARMUP_N, replace=False)
warmup = np.asarray(base[np.sort(idx)], dtype=np.float32)
if args.metric == "cosine":
    def normalizar(x):
        n = np.linalg.norm(x, axis=1, keepdims=True); n[n == 0] = 1
        return x / n
    queries, warmup = normalizar(queries), normalizar(warmup)
queries, warmup = queries.tolist(), warmup.tolist()

if args.motor == "qdrant":
    CONTAINER = "qdrant"
    URL_VAZIO = "http://localhost:6333/"
    URL_INFO = f"http://localhost:6333/collections/{COLLECTION}"
    URL_CONSULTA = f"{URL_INFO}/points/search"

    def pronto():
        info = requests.get(URL_INFO, timeout=10).json()["result"]
        return (info["status"] == "green" and info["points_count"] == 1_000_000
                and (info.get("indexed_vectors_count") or 0) >= info["points_count"])

    def consultar(sessao, v):
        t0 = time.perf_counter()
        r = sessao.post(URL_CONSULTA, json={"vector": v, "limit": 10, "params": {"hnsw_ef": EF_SEARCH}})
        cliente = (time.perf_counter() - t0) * 1000
        r.raise_for_status()
        return cliente, r.json()["time"] * 1000

    def url_consulta():
        return URL_CONSULTA
elif args.motor == "pgvector":
    import psycopg2
    CONTAINER = "pgvector"
    SQL = (f"SELECT id FROM {COLLECTION} ORDER BY embedding "
           f"{'<->' if args.metric == 'l2' else '<=>'} %s::vector LIMIT 10;")

    def ligar():
        conn = psycopg2.connect(dbname="vectordb", user="postgres", password="postgres",
                                host="127.0.0.1", port=5432, options=f"-c hnsw.ef_search={EF_SEARCH}")
        conn.autocommit = True
        return conn

    def pronto():
        conn = ligar(); cur = conn.cursor()
        cur.execute("SELECT to_regclass(%s) IS NOT NULL;", (COLLECTION,))
        existe = cur.fetchone()[0]
        conn.close()
        if not existe:
            raise KeyError(COLLECTION)
        return True

    def consultar(cur, v):
        t0 = time.perf_counter()
        cur.execute(SQL, (v,)); cur.fetchall()
        return (time.perf_counter() - t0) * 1000, float("nan")

    def vazio(cur):
        t0 = time.perf_counter()
        cur.execute("SELECT 1;"); cur.fetchall()
        return (time.perf_counter() - t0) * 1000

    def url_consulta():
        return None
else:
    CONTAINER = "chromadb"
    BASE = "http://localhost:8000/api/v2"
    URL_VAZIO = f"{BASE}/heartbeat"
    URL_COLECOES = f"{BASE}/tenants/default_tenant/databases/default_database/collections"

    def url_consulta():
        cid = requests.get(f"{URL_COLECOES}/{COLLECTION}", timeout=10).json()["id"]
        return f"{URL_COLECOES}/{cid}/query"

    def pronto():
        requests.get(URL_VAZIO, timeout=10).raise_for_status()
        url_consulta()
        return True

    def consultar(sessao, v):
        t0 = time.perf_counter()
        r = sessao.post(URL_CONSULTA, json={"query_embeddings": [v], "n_results": 10,
                                            "include": ["metadatas", "documents", "distances"]})
        cliente = (time.perf_counter() - t0) * 1000
        r.raise_for_status()
        return cliente, float("nan")


def vazio_http(sessao):
    t0 = time.perf_counter()
    r = sessao.get(URL_VAZIO)
    ms = (time.perf_counter() - t0) * 1000
    r.raise_for_status()
    return ms


def reiniciar():
    subprocess.run(["docker", "restart", CONTAINER], check=True, capture_output=True)
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < 600:
        try:
            if pronto():
                return
        except Exception:
            pass
        time.sleep(1)
    raise TimeoutError(f"O {CONTAINER} não ficou pronto.")


try:
    if not pronto():
        raise SystemExit(f"A coleção {COLLECTION} não está pronta.")
except (KeyError, ValueError):
    raise SystemExit(f"A coleção {COLLECTION} não existe. Criar com: python ram_inserir_{args.motor}.py --metric {args.metric}")
except Exception as e:
    raise SystemExit(f"Não foi possível contactar o {CONTAINER}: {e}")
if args.motor == "qdrant":
    seg = requests.get(URL_INFO, timeout=10).json()["result"].get("segments_count")
    print(f"Coleção {COLLECTION}: {seg} segmentos.")

with open(CSV_FILE, "w", newline="") as f:
    csv.writer(f).writerow(["Replica", "Consulta", "Pesquisa_ms", "Vazio_ms", "Servidor_ms"])

if args.motor != "pgvector":
    vazio = vazio_http


def durações_log(marcador):
    """Durações das consultas registadas pelo PostgreSQL depois do marcador."""
    log = subprocess.run(["docker", "logs", CONTAINER], capture_output=True, text=True, errors="replace")
    texto = log.stdout + log.stderr
    texto = texto[texto.rfind(marcador):]
    return [float(m.group(1)) for m in
            re.finditer(r"duration: ([\d.]+) ms\s+statement: SELECT id FROM " + COLLECTION, texto)]


for rep in range(1, args.replicas + 1):
    reiniciar()
    URL_CONSULTA = url_consulta()
    if args.motor == "pgvector":
        conn = ligar(); sessao = conn.cursor()
    else:
        sessao = requests.Session()
    print(f"[{args.motor} {args.metric}] réplica {rep}: aquecimento ({WARMUP_N} vetores)...", flush=True)
    for w in warmup:
        consultar(sessao, w)
        vazio(sessao)
    if args.motor == "pgvector":
        marcador = "pedido_vazio_" + uuid.uuid4().hex
        sessao.execute("SET log_min_duration_statement = 0;")
        sessao.execute("SELECT %s;", (marcador,))
    linhas = []
    for i, q in enumerate(queries, start=1):
        v_ms = vazio(sessao)
        c_ms, s_ms = consultar(sessao, q)
        linhas.append([rep, i, round(c_ms, 4), round(v_ms, 4), round(s_ms, 4)])
    if args.motor == "pgvector":
        sessao.execute("SET log_min_duration_statement = -1;")
        conn.close()
        dur = durações_log(marcador)
        if len(dur) == len(linhas):
            for l, d in zip(linhas, dur):
                l[4] = d
        else:
            print(f"  AVISO: {len(dur)} durações no log, esperadas {len(linhas)}; Servidor_ms fica vazio.")
    else:
        sessao.close()
    with open(CSV_FILE, "a", newline="") as f:
        csv.writer(f).writerows(linhas)
    c = np.array([l[2] for l in linhas]); v = np.array([l[3] for l in linhas]); s = np.array([l[4] for l in linhas])
    texto = (f"  consulta p50 {np.median(c):.3f} ms | pedido vazio p50 {np.median(v):.3f} ms | "
             f"estimativa do servidor {np.median(c) - np.median(v):.3f} ms (mediana das diferenças {np.median(c - v):.3f})")
    if args.motor == "qdrant":
        texto += f" | campo time do Qdrant p50 {np.median(s):.3f} ms"
    elif args.motor == "pgvector" and not np.isnan(s).all():
        texto += f" | log do PostgreSQL p50 {np.nanmedian(s):.3f} ms"
    print(texto, flush=True)

print(f"\nFeito -> {CSV_FILE}")
