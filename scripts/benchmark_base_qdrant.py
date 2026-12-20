"""
Benchmark de base: Qdrant | L2 ou Cosseno

10 réplicas em 5 escalas (100 a 1M vetores), com 10 000 consultas por escala.
Em cada réplica o contentor é reiniciado. Para cada escala regista o tempo de
inserção, o tempo de construção do índice, o tempo total até a coleção estar
pronta, a RAM (pico na construção e média nas consultas, em relação ao repouso,
como no docker stats), as latências p50/p95/p99, o QPS e o Recall@10.

A indexação fica desligada durante o upload (indexing_threshold = 0) e é ligada
no fim com 1 KB, para o HNSW ser construído em todas as escalas. Com o valor por
omissão (20 000 KB), o Qdrant faz pesquisa exaustiva até aos 100 000 vetores.

Com --protocolo lote repete só a escala de 100 000 vetores com o protocolo do
ensaio de inserção em lote (lote_inserir_qdrant.py): a coleção é criada com
indexing_threshold = 1000 KB e o índice é construído durante o upload. Tudo o
resto fica igual. Os resultados vão para results_qdrant_<metrica>_protocolo_lote.csv,
sem tocar no ficheiro do benchmark de base.

Com --cliente http repete só a escala de 1 000 000 vetores com as consultas
(aquecimento incluído) feitas por pedidos HTTP diretos, como no
diagnostico_qdrant.py, em vez do qdrant-client. A inserção e a indexação
continuam a ser feitas pelo qdrant-client, para os tempos ficarem comparáveis.
Os resultados vão para results_qdrant_<metrica>_http.csv.

Com --segmentos 1 repete só a escala de 1 000 000 vetores com a coleção criada
com default_segment_number = 1, para o índice ser um único grafo HNSW em vez de
um grafo por segmento (4 na campanha principal). Tudo o resto fica igual. Regista
o número de segmentos da coleção depois da indexação, numa coluna a mais
(Segments). Os resultados vão para results_qdrant_<metrica>_1seg.csv.

Uso: python benchmark_base_qdrant.py --metric l2
     python benchmark_base_qdrant.py --metric l2 --protocolo lote
     python benchmark_base_qdrant.py --metric l2 --cliente http
     python benchmark_base_qdrant.py --metric l2 --segmentos 1
"""
import argparse
import csv
import threading
import time

import docker
import numpy as np
import requests
from qdrant_client import QdrantClient
from qdrant_client.models import (CollectionStatus, Distance, HnswConfigDiff,
                                  OptimizersConfigDiff, SearchParams, VectorParams)

CONTAINER_NAME = "qdrant"
SCALES         = [100, 1_000, 10_000, 100_000, 1_000_000]
REPLICATES     = 10
QUERY_FILE     = "sift/sift_query.npy"
WARMUP_QUERIES = 50
TIMEOUT_S      = 1800
ESCALA_LOTE    = 100_000     # única escala repetida com --protocolo lote
LIMIAR_LOTE_KB = 1000        # INDEXING_THRESHOLD_KB do lote_inserir_qdrant.py
ESCALA_HTTP    = 1_000_000   # única escala repetida com --cliente http
ESCALA_SEG     = 1_000_000   # única escala repetida com --segmentos
SEARCH_URL     = "http://localhost:6333/collections/sift_bench/points/search"

METRIC_CONFIG = {
    "l2":     {"distance": Distance.EUCLID, "gt_dir": "sift/gt", "normalize": False,
               "results_file": "results_qdrant_l2.csv"},
    "cosine": {"distance": Distance.COSINE, "gt_dir": "sift/gt_cosine", "normalize": True,
               "results_file": "results_qdrant_cosine.csv"},
}

# --- Memória (igual nos três scripts) ---
# Mesmo valor do docker stats (usage - inactive_file), separado em construção e consultas.
def ram_gb(container) -> float:
    ms = container.stats(stream=False)["memory_stats"]
    return (ms["usage"] - ms.get("stats", {}).get("inactive_file", 0)) / (1024 ** 3)


def medir_repouso(container_name: str, pausa_s: float = 5.0, amostras: int = 5) -> float:
    time.sleep(pausa_s)
    cont = docker.from_env().containers.get(container_name)
    leituras = []
    for _ in range(amostras):
        leituras.append(ram_gb(cont))
        time.sleep(0.5)
    return float(np.median(leituras))


class DockerMonitor(threading.Thread):
    """Amostra a memória a cada 0,5 s, guardando a fase em que cada leitura foi feita."""
    def __init__(self, container_name):
        super().__init__()
        self.container = docker.from_env().containers.get(container_name)
        self.amostras = []          # (fase, GB)
        self.fase = "construcao"
        self.stop_flag = False

    def run(self):
        while not self.stop_flag:
            try:
                self.amostras.append((self.fase, ram_gb(self.container)))
                time.sleep(0.5)
            except Exception:
                break

    def stop(self):
        self.stop_flag = True

    def resultados(self, repouso):
        constr = [v for f, v in self.amostras if f == "construcao"] or [repouso]
        consul = [v for f, v in self.amostras if f == "consultas"] or [repouso]
        return max(constr) - repouso, float(np.mean(consul)) - repouso
# ---


def reiniciar_contentor(container_name: str, esperar_pronto, timeout_s: int = 600) -> None:
    """Reinicia o contentor e espera que o serviço volte a responder."""
    docker.from_env().containers.get(container_name).restart()
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < timeout_s:
        try:
            if esperar_pronto():
                return
        except Exception:
            pass
        time.sleep(1)
    raise TimeoutError(f"O contentor {container_name} não ficou pronto após o reinício.")


def normalize(v):
    n = np.linalg.norm(v, axis=1, keepdims=True); n[n == 0] = 1
    return v / n


def calculate_recall(results, gt, k=10):
    return sum(len(set(results[i]) & set(gt[i][:k])) for i in range(len(results))) / (len(results) * k)


def esperar_indexacao(client, n):
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < TIMEOUT_S:
        info = client.get_collection("sift_bench")
        if info.status == CollectionStatus.GREY:
            client.update_collection("sift_bench", optimizer_config=OptimizersConfigDiff())
        if (info.status == CollectionStatus.GREEN and (info.points_count or 0) == n
                and (info.indexed_vectors_count or 0) >= n):
            return
        time.sleep(0.2)
    raise TimeoutError("A indexação não terminou dentro do limite.")


def run_bench(metric, protocolo="base", cliente="qdrant-client", segmentos=None):
    cfg = METRIC_CONFIG[metric]
    lote = protocolo == "lote"
    http = cliente == "http"
    seg = segmentos is not None
    if sum([lote, http, seg]) > 1:
        raise SystemExit("--protocolo lote, --cliente http e --segmentos são ensaios separados; usar um de cada vez.")
    escalas = ([ESCALA_LOTE] if lote else [ESCALA_HTTP] if http
               else [ESCALA_SEG] if seg else SCALES)
    sufixo = ("_protocolo_lote" if lote else "_http" if http
              else f"_{segmentos}seg" if seg else "")
    results_file = cfg["results_file"].replace(".csv", sufixo + ".csv")
    client = QdrantClient(host="localhost", port=6333, timeout=300)
    query_vecs = np.load(QUERY_FILE).astype(np.float32)
    if cfg["normalize"]:
        query_vecs = normalize(query_vecs)
    query_list = query_vecs.tolist()
    sessao = requests.Session() if http else None

    def pesquisar(i):
        if http:
            r = sessao.post(SEARCH_URL, json={"vector": query_list[i], "limit": 10,
                                              "params": {"hnsw_ef": 64}})
            r.raise_for_status()
            return [int(h["id"]) for h in r.json()["result"]]
        hits = client.search("sift_bench", query_vector=query_vecs[i], limit=10,
                             search_params=SearchParams(hnsw_ef=64))
        return [int(h.id) for h in hits]

    with open(results_file, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["Replicate", "Scale", "Ingest_Time_s", "Index_Build_s", "Ready_Time_s",
                "RAM_Baseline_GB", "RAM_Build_Peak_GB", "RAM_Query_Avg_GB",
                "p50_ms", "p95_ms", "p99_ms", "QPS", "Recall@10"] + (["Segments"] if seg else []))
        for r in range(1, REPLICATES + 1):
            print(f"\n=== RÉPLICA {r} ===")
            reiniciar_contentor(CONTAINER_NAME, lambda: client.get_collections() is not None)
            for n in escalas:
                vecs = np.load(f"sift/subsets/sift_base_{n}.npy").astype(np.float32)
                gt = np.load(f"{cfg['gt_dir']}/gt_{n}.npy")
                if cfg["normalize"]:
                    vecs = normalize(vecs)

                # apagar a coleção anterior antes de medir o repouso
                if client.collection_exists("sift_bench"):
                    client.delete_collection("sift_bench")
                repouso = medir_repouso(CONTAINER_NAME)

                client.create_collection(
                    collection_name="sift_bench",
                    vectors_config=VectorParams(size=128, distance=cfg["distance"]),
                    hnsw_config=HnswConfigDiff(m=16, ef_construct=200),
                    optimizers_config=OptimizersConfigDiff(
                        indexing_threshold=LIMIAR_LOTE_KB if lote else 0,
                        default_segment_number=segmentos if seg else None))

                monitor = DockerMonitor(CONTAINER_NAME); monitor.start()
                t0 = time.perf_counter()
                client.upload_collection("sift_bench", vectors=vecs, ids=list(range(n)), batch_size=1000)
                t1 = time.perf_counter()
                if not lote:
                    client.update_collection("sift_bench",
                                             optimizer_config=OptimizersConfigDiff(indexing_threshold=1))
                esperar_indexacao(client, n)
                t2 = time.perf_counter()
                if seg:
                    n_seg = client.get_collection("sift_bench").segments_count
                    print(f"  Segmentos depois da indexação: {n_seg}")
                    if n_seg != segmentos + 1:
                        print(f"  AVISO: a coleção tem {n_seg} segmentos; esperavam-se {segmentos + 1} (os com dados e um vazio para novas escritas).")

                for i in range(WARMUP_QUERIES):
                    pesquisar(i)
                monitor.fase = "consultas"
                lat, res = [], []
                for i in range(len(query_vecs)):
                    ta = time.perf_counter()
                    ids = pesquisar(i)
                    lat.append(time.perf_counter() - ta)
                    res.append(ids)
                monitor.stop(); monitor.join()

                pico, media = monitor.resultados(repouso)
                lat_ms = np.array(lat) * 1000
                p50, p95, p99 = np.percentile(lat_ms, [50, 95, 99])
                qps = len(query_vecs) / np.sum(lat)
                rec = calculate_recall(res, gt)
                writer.writerow([r, n, f"{t1-t0:.4f}", f"{t2-t1:.4f}", f"{t2-t0:.4f}",
                                 f"{repouso:.4f}", f"{pico:.4f}", f"{media:.4f}",
                                 f"{p50:.4f}", f"{p95:.4f}", f"{p99:.4f}", f"{qps:.2f}", f"{rec:.4f}"]
                                + ([n_seg] if seg else []))
                f.flush()
                print(f"  N={n}: ingestão {t1-t0:.1f}s + índice {t2-t1:.1f}s | p50={p50:.2f}ms "
                      f"QPS={qps:.0f} Recall={rec:.4f} | RAM pico +{pico:.2f} GB, consultas +{media:.2f} GB")
    if sessao:
        sessao.close()
    print(f"\nBenchmark concluído -> {results_file}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--metric", choices=["l2", "cosine"], required=True)
    p.add_argument("--protocolo", choices=["base", "lote"], default="base",
                   help="lote: só 100 000 vetores, com o indexing_threshold do ensaio de lote")
    p.add_argument("--cliente", choices=["qdrant-client", "http"], default="qdrant-client",
                   help="http: só 1 000 000 vetores, com as consultas por pedidos HTTP diretos")
    p.add_argument("--segmentos", type=int, choices=[1], default=None,
                   help="1: só 1 000 000 vetores, com a coleção num único segmento")
    args = p.parse_args()
    run_bench(args.metric, args.protocolo, args.cliente, args.segmentos)
