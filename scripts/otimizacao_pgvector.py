"""
Otimização dos parâmetros do HNSW: pgvector | L2 ou Cosseno

Testa m em {16, 24, 32} e ef_search em {64, 128, 256} (ef_construction = 200).
Para cada combinação mede o Recall@10 e o p50 em 1 000 consultas e a memória do
contentor separada em memória do processo (anon), cache de ficheiros (file) e
memória partilhada (shmem). Uma execução por configuração.

Com --m e --replica repete só os valores de m indicados (cada um com os três
valores de ef_search) e escreve noutro ficheiro, com o sufixo _rep<N>, sem tocar
no ficheiro da execução original. Usado para as réplicas (Secção 4.1.4).

Com --perfil afinado (Secção 4.1.9) liga-se ao contentor pgvector-tuned
(docker/pgvector-tuned-compose.yml, porta 5433, shared_buffers = 2 GB) e usa
maintenance_work_mem = 2 GB na sessão, como o benchmark_base_pgvector.py
--perfil afinado. Confirma o shared_buffers no servidor e o maintenance_work_mem
na sessão, e regista o aviso do pgvector se o grafo deixar de caber em memória.
Com --ef-search mede só os valores indicados. O ficheiro leva o sufixo _afinado.

Uso: python otimizacao_pgvector.py --metric l2
     python otimizacao_pgvector.py --metric l2 --m 24 --replica 1
     python otimizacao_pgvector.py --metric l2 --perfil afinado --m 16 --ef-search 64 80 96 112 128 --replica 1
"""
import argparse
import numpy as np
import time
import csv
import psycopg2
import docker
from psycopg2.extras import execute_values
from pgvector.psycopg2 import register_vector

# --- Configuração ---
DATA_FILE        = "sift/subsets/sift_base_1000000.npy"
QUERIES_FILE     = "sift/sift_query.npy"
PG_TABLE         = "items_optimize"
TOTAL_VECTORS    = 1_000_000
NUM_QUERIES      = 1_000
EF_CONSTRUCTION  = 200
WARMUP_QUERIES   = 50
CONTAINER_NAME   = "pgvector"

PERFIS = {
    "omissao": {"container": "pgvector", "port": 5432, "shared_buffers": None,
                "maintenance_work_mem": "1GB", "sufixo": ""},
    "afinado": {"container": "pgvector-tuned", "port": 5433, "shared_buffers": "2GB",
                "maintenance_work_mem": "2GB", "sufixo": "_afinado"},
}

M_VALUES         = [16, 24, 32]
EF_SEARCH_VALUES = [64, 128, 256]

METRIC_CONFIG = {
    "l2": {
        "hnsw_ops":    "vector_l2_ops",
        "query_op":    "<->",
        "gt_file":     "sift/gt/gt_1000000.npy",
        "normalize":   False,
        "csv_file":    "resultados_otimizacao_pgvector_L2.csv",
        "label":       "L2",
    },
    "cosine": {
        "hnsw_ops":    "vector_cosine_ops",
        "query_op":    "<=>",
        "gt_file":     "sift/gt_cosine/gt_1000000.npy",
        "normalize":   True,
        "csv_file":    "resultados_otimizacao_pgvector_Cosine.csv",
        "label":       "Cosine",
    },
}

# --- Funções auxiliares ---
def normalize(vectors: np.ndarray) -> np.ndarray:
    """Normaliza vetores para norma unitária."""
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms[norms == 0] = 1
    return vectors / norms

def calc_recall(results, ground_truth, k=10) -> float:
    hits = sum(len(set(res) & set(gt_row[:k])) for res, gt_row in zip(results, ground_truth))
    return (hits / (len(results) * k)) * 100

def medir_memoria(container_name: str, amostras: int = 5, intervalo_s: float = 0.5) -> dict:
    """Memória do contentor (cgroup v2), medida da mesma forma nos três motores.

    Devolve, em GB, a mediana de várias leituras de:
      - Total_GB: memory_stats.usage (total);
      - Anon_GB:  memória anónima, alocada pelo próprio processo (heap);
      - File_GB:  páginas de ficheiros em cache (inclui ficheiros mapeados);
      - Shmem_GB: memória partilhada (contabilizada dentro de File_GB).
    """
    cont = docker.from_env().containers.get(container_name)
    leituras = []
    for _ in range(amostras):
        ms = cont.stats(stream=False)["memory_stats"]
        st = ms.get("stats", {})
        leituras.append((ms["usage"], st.get("anon", 0), st.get("file", 0), st.get("shmem", 0)))
        time.sleep(intervalo_s)
    gb = 1024 ** 3
    med = lambda i: float(np.median([l[i] for l in leituras])) / gb
    return {"Total_GB": med(0), "Anon_GB": med(1), "File_GB": med(2), "Shmem_GB": med(3)}

# --- Ciclo principal ---
def run_optimization(metric: str, m_values=None, replica=None, perfil="omissao", ef_values=None):
    cfg = METRIC_CONFIG[metric]
    pf = PERFIS[perfil]
    m_list = m_values or M_VALUES
    ef_list = ef_values or EF_SEARCH_VALUES
    csv_file = cfg["csv_file"].replace(".csv", pf["sufixo"] + ".csv")
    if replica is not None:
        csv_file = csv_file.replace(".csv", "_rep{}.csv".format(replica))
    conn = psycopg2.connect(dbname="vectordb", user="postgres", password="postgres", host="localhost",
                            port=pf["port"])
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")
    register_vector(conn)

    if pf["shared_buffers"]:
        cur.execute("SHOW shared_buffers;")
        sb = cur.fetchone()[0]
        print(f"  shared_buffers = {sb}")
        if sb != pf["shared_buffers"]:
            raise SystemExit(f"shared_buffers é {sb}; esperado {pf['shared_buffers']}. Confirmar o contentor {pf['container']}.")
    cur.execute("SET maintenance_work_mem = '{}';".format(pf["maintenance_work_mem"]))
    cur.execute("SHOW maintenance_work_mem;")
    mwm = cur.fetchone()[0]
    print(f"  maintenance_work_mem na sessão = {mwm}")
    if mwm != pf["maintenance_work_mem"]:
        raise SystemExit(f"maintenance_work_mem na sessão é {mwm}; esperado {pf['maintenance_work_mem']}.")
    
    print("A carregar dados para a RAM...")
    base_vectors = np.load(DATA_FILE)[:TOTAL_VECTORS].astype(np.float32)
    queries      = np.load(QUERIES_FILE)[:NUM_QUERIES].astype(np.float32)
    gt           = np.load(cfg["gt_file"])[:NUM_QUERIES]
    
    if cfg["normalize"]:
        base_vectors = normalize(base_vectors)
        queries      = normalize(queries)
    
    # Criar tabela
    print(f"\n[FASE 1] A criar tabela '{PG_TABLE}'...")
    cur.execute(f"DROP TABLE IF EXISTS {PG_TABLE};")
    cur.execute(f"CREATE TABLE {PG_TABLE} (id INTEGER PRIMARY KEY, embedding vector(128));")
    
    print(f"A inserir {TOTAL_VECTORS:,} vetores (Bulk insert, pode demorar)...")
    data_to_insert = [(i, v.tolist()) for i, v in enumerate(base_vectors)]
    execute_values(cur, f"INSERT INTO {PG_TABLE} (id, embedding) VALUES %s", data_to_insert, page_size=10_000)
    
    # Criar o header do CSV
    with open(csv_file, "w", newline="") as f:
        csv.writer(f).writerow(["DB", "Metric", "m", "ef_search", "Recall_10", "p50_ms", "Total_GB", "Anon_GB", "File_GB", "Shmem_GB"])
    
    query_sql = f"SELECT id FROM {PG_TABLE} ORDER BY embedding {cfg['query_op']} %s::vector LIMIT 10;"
    
    for m in m_list:
        print(f"\n=== m={m} | A construir índice HNSW ===")
        cur.execute("DROP INDEX IF EXISTS idx_optimize;")
        del conn.notices[:]
        cur.execute(f"""
            CREATE INDEX idx_optimize ON {PG_TABLE} 
            USING hnsw (embedding {cfg['hnsw_ops']}) 
            WITH (m = {m}, ef_construction = {EF_CONSTRUCTION});
        """)
        print(f"  Índice pronto.")
        for aviso in conn.notices:
            print("  " + aviso.strip().replace("\n", " | "))
        
        cur.execute("SET enable_seqscan = off;")  # Forçar uso do índice
        
        for ef_s in ef_list:
            print(f"  -> ef_search={ef_s}")
            cur.execute(f"SET hnsw.ef_search = {ef_s};")
            
            # Warmup para estabilizar a buffer pool
            for q in queries[:WARMUP_QUERIES]:
                cur.execute(query_sql, (q.tolist(),))
                cur.fetchall()
            
            latencies, results = [], []
            for q in queries:
                t0 = time.perf_counter()
                cur.execute(query_sql, (q.tolist(),))
                results.append([row[0] for row in cur.fetchall()])
                latencies.append((time.perf_counter() - t0) * 1000)
            
            recall = calc_recall(results, gt)
            p50    = np.percentile(latencies, 50)
            
            mem = medir_memoria(pf["container"])
            print(f"     Recall={recall:.2f}% | p50={p50:.2f}ms | total={mem['Total_GB']:.2f} GB "
                  f"(anon {mem['Anon_GB']:.2f}, file {mem['File_GB']:.2f}, shmem {mem['Shmem_GB']:.2f})")
            
            with open(csv_file, "a", newline="") as f:
                csv.writer(f).writerow([
                    "pgvector", cfg["label"], m, ef_s, 
                    round(recall, 2), round(p50, 2), round(mem["Total_GB"], 3), round(mem["Anon_GB"], 3), round(mem["File_GB"], 3), round(mem["Shmem_GB"], 3)
                ])
    
    cur.close()
    conn.close()
    print(f"\nFeito! Ficheiro: {csv_file}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Otimização pgvector")
    parser.add_argument("--metric", choices=["l2", "cosine"], required=True)
    parser.add_argument("--m", type=int, nargs="+", choices=[16, 24, 32],
                        help="só estes valores de m (por omissão, os três)")
    parser.add_argument("--replica", type=int, help="número da réplica; escreve em <ficheiro>_rep<N>.csv")
    parser.add_argument("--perfil", choices=list(PERFIS), default="omissao",
                        help="afinado: contentor pgvector-tuned, com maintenance_work_mem = 2 GB")
    parser.add_argument("--ef-search", type=int, nargs="+", help="só estes valores de ef_search")
    args = parser.parse_args()
    run_optimization(args.metric, args.m, args.replica, args.perfil, args.ef_search)
