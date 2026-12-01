"""
Otimização do Qdrant com a forma de medir a memória usada numa versão anterior
do script: memória total do contentor, lida logo a seguir à indexação, sem
reiniciar o contentor e com a coleção em memória (sem on_disk). Usada para
tentar reproduzir a leitura de cerca de 8 GiB de RAM.

A medição (RAM_GB) é a dessa versão: usage - cache. Em cgroups v2 a chave
"cache" não existe, pelo que o valor é o uso total do contentor, incluindo a
cache de ficheiros.

Em relação a essa versão, só mudam o nome do ficheiro de saída, para não
substituir os resultados atuais, e quatro colunas novas que decompõem a leitura
(memória anónima, cache de ficheiros, e a parte ativa e inativa dessa cache).
"""
import argparse
import numpy as np
import time
import csv
import docker
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, HnswConfigDiff, SearchParams

# ---------------- CONFIG ----------------

CONTAINER_NAME  = "qdrant"
DATA_FILE       = "sift/subsets/sift_base_1000000.npy"
QUERIES_FILE    = "sift/sift_query.npy"
TOTAL_VECTORS   = 1_000_000
NUM_QUERIES     = 1_000
EF_CONSTRUCTION = 200
COLLECTION_NAME = "optimize_test"

M_VALUES         = [16, 24, 32]
EF_SEARCH_VALUES = [64, 128, 256]

METRIC_CONFIG = {
    "l2": {
        "distance":  Distance.EUCLID,
        "gt_file":   "sift/gt/gt_1000000.npy",
        "normalize": False,
        "csv_file":  "resultados_otimizacao_qdrant_L2_memoria_sem_reinicio.csv",
        "label":     "L2",
    },
    "cosine": {
        "distance":  Distance.COSINE,
        "gt_file":   "sift/gt_cosine/gt_1000000.npy",
        "normalize": True,
        "csv_file":  "resultados_otimizacao_qdrant_Cosine_memoria_sem_reinicio.csv",
        "label":     "Cosine",
    },
}

# ---------------- UTILS ----------------

def normalize(vectors: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms[norms == 0] = 1
    return vectors / norms


def calc_recall(results, ground_truth, k=10) -> float:
    hits = sum(
        len(set(res) & set(gt_row[:k]))
        for res, gt_row in zip(results, ground_truth)
    )
    return (hits / (len(results) * k)) * 100



def get_container_ram_gb(container_name: str) -> float:
    try:
        client = docker.from_env()
        container = client.containers.get(container_name)
        stats = container.stats(stream=False)

        usage = stats["memory_stats"]["usage"]
        cache = stats["memory_stats"]["stats"].get("cache", 0)

        real_usage = usage - cache

        return real_usage / (1024 ** 3)  # bytes ? GB

    except Exception:
        return 0.0

def get_decomposicao_gb(container_name: str):
    # Não altera a medição original: lê à parte as parcelas do mesmo cgroup
    try:
        s = docker.from_env().containers.get(container_name).stats(stream=False)["memory_stats"].get("stats", {})
        return tuple(round(s.get(k, 0) / (1024 ** 3), 3) for k in ("anon", "file", "active_file", "inactive_file"))
    except Exception:
        return (0.0, 0.0, 0.0, 0.0)

# ---------------- BENCH ----------------

def run_optimization(metric: str):
    cfg = METRIC_CONFIG[metric]

    client = QdrantClient(host="localhost", port=6333, timeout=300)

    print("A carregar dados...")
    base_vectors = np.load(DATA_FILE)[:TOTAL_VECTORS].astype(np.float32)
    queries      = np.load(QUERIES_FILE)[:NUM_QUERIES].astype(np.float32)
    gt           = np.load(cfg["gt_file"])[:NUM_QUERIES]

    if cfg["normalize"]:
        base_vectors = normalize(base_vectors)
        queries      = normalize(queries)

    ids = list(range(TOTAL_VECTORS))

    with open(cfg["csv_file"], "w", newline="") as f:
        csv.writer(f).writerow([
            "DB", "Metric", "m", "ef_search",
            "Recall_10", "p50_ms", "RAM_GB",
            "Anon_GB", "File_GB", "Active_file_GB", "Inactive_file_GB"
        ])

    for m in M_VALUES:
        print(f"\n=== m={m} ===")

        if client.collection_exists(COLLECTION_NAME):
            client.delete_collection(COLLECTION_NAME)

        client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(size=128, distance=cfg["distance"]),
            hnsw_config=HnswConfigDiff(m=m, ef_construct=EF_CONSTRUCTION)
        )

        client.upload_collection(
            collection_name=COLLECTION_NAME,
            vectors=base_vectors,
            ids=ids,
            batch_size=10_000
        )

        # Espera index
        deadline = time.time() + 600
        while time.time() < deadline:
            try:
                info = client.get_collection(COLLECTION_NAME)
                status = str(info.status).lower()
                if "green" in status:
                    break
            except:
                pass
            time.sleep(5)

        
        ram_gb = get_container_ram_gb(CONTAINER_NAME)
        anon_gb, file_gb, active_gb, inactive_gb = get_decomposicao_gb(CONTAINER_NAME)
        print(f"Pronto | RAM={ram_gb:.3f} GB | anon {anon_gb} | file {file_gb} (ativa {active_gb}, inativa {inactive_gb})")

        for ef_s in EF_SEARCH_VALUES:
            print(f"  -> ef_search={ef_s}")

            latencies = []
            results = []

            for q in queries:
                t0 = time.perf_counter()

                res = client.search(
                    collection_name=COLLECTION_NAME,
                    query_vector=q,
                    limit=10,
                    search_params=SearchParams(hnsw_ef=ef_s)
                )

                latencies.append((time.perf_counter() - t0) * 1000)
                results.append([int(hit.id) for hit in res])

            recall = calc_recall(results, gt)
            p50    = np.percentile(latencies, 50)

            print(f"     Recall={recall:.2f}% | p50={p50:.2f}ms")

            with open(cfg["csv_file"], "a", newline="") as f:
                csv.writer(f).writerow([
                    "Qdrant", cfg["label"], m, ef_s,
                    round(recall, 2), round(p50, 2), round(ram_gb, 3),
                    anon_gb, file_gb, active_gb, inactive_gb
                ])

    print(f"\nFeito! -> {cfg['csv_file']}")


# ---------------- MAIN ----------------

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--metric", choices=["l2", "cosine"], required=True)
    args = parser.parse_args()

    run_optimization(args.metric)