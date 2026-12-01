"""
Benchmark de base: pgvector | L2 ou Cosseno

10 réplicas em 5 escalas (100 a 1M vetores), com 10 000 consultas por escala.
Em cada réplica o contentor é reiniciado. Para cada escala regista o tempo de
inserção, o tempo de construção do índice, o tempo total até a coleção estar
pronta, a RAM (pico na construção e média nas consultas, em relação ao repouso,
como no docker stats), as latências p50/p95/p99, o QPS e o Recall@10.

Com --perfil afinado corre só a escala de 1 000 000 de vetores contra o
contentor pgvector-tuned (docker/pgvector-tuned-compose.yml, porta 5433), com
shared_buffers = 2 GB, effective_cache_size = 6 GB e maintenance_work_mem = 2 GB.
Tudo o resto fica igual: 10 réplicas, reinício em cada réplica, m = 16,
ef_construction = 200, ef_search = 64, aquecimento e 10 000 consultas. Antes de
começar, confirma os três parâmetros no servidor. Os resultados vão para
results_pgvector_<metrica>_afinado.csv, sem tocar no ficheiro do benchmark de base.

Com --perfil controlo corre só a escala de 1 000 000 contra o contentor pgvector
da tese (configuração por omissão), para comparar com o afinado nas mesmas
condições e no mesmo período. Escreve results_pgvector_<metrica>_controlo.csv.

Os perfis buffers e mwm completam o desenho 2x2 com o afinado e o controlo, para
separar o efeito de cada parâmetro (3 réplicas, só 1M):
  --perfil buffers: contentor pgvector-tuned (shared_buffers = 2 GB), mas com
                    maintenance_work_mem = 1 GB na sessão, como no controlo;
  --perfil mwm:     contentor pgvector (shared_buffers = 128 MB), mas com
                    maintenance_work_mem = 2 GB na sessão, como no afinado.
Em todos os perfis exceto o de omissão, o script confirma com SHOW o valor do
maintenance_work_mem na sessão, depois do SET, e regista o aviso do pgvector
quando o grafo deixa de caber em memória durante o CREATE INDEX (NOTICE
"hnsw graph no longer fits into maintenance_work_mem"). Os dois ficam em
colunas do CSV e o texto dos avisos em results_pgvector_<metrica>_<perfil>_avisos.txt.

Com --ef-search (ensaio exploratório, não usado na tese; a comparação com o Recall@10
do Qdrant da Secção 4.1.9 usa o otimizacao_pgvector.py), cada réplica constrói o
índice uma vez e mede as 10 000 consultas para cada valor de ef_search indicado,
com o aquecimento repetido antes de cada valor. O CSV ganha a coluna ef_search e
o ficheiro leva o sufixo _ef<valor> (um valor) ou _ef_varrimento (vários), para
não substituir o do perfil. --replicas muda o número de réplicas do perfil.
  python benchmark_base_pgvector.py --metric l2 --perfil afinado --ef-search 80 88 96 104 112 --replicas 1
  python benchmark_base_pgvector.py --metric l2 --perfil afinado --ef-search 96

Uso: python benchmark_base_pgvector.py --metric l2
     python benchmark_base_pgvector.py --metric l2 --perfil afinado
     python benchmark_base_pgvector.py --metric l2 --perfil controlo
     python benchmark_base_pgvector.py --metric l2 --perfil buffers
     python benchmark_base_pgvector.py --metric l2 --perfil mwm
"""
import argparse
import csv
import os
import threading
import time

import docker
import numpy as np
import psycopg2
from pgvector.psycopg2 import register_vector
from psycopg2.extras import execute_values

CONTAINER_NAME   = "pgvector"
BASE_DIR         = os.getcwd()   # pasta de onde se corre o script
SCALES           = [100, 1_000, 10_000, 100_000, 1_000_000]
REPLICATES       = 10
QUERY_FILE       = os.path.join(BASE_DIR, "sift/sift_query.npy")
WARMUP_QUERIES   = 50
INSERT_PAGE_SIZE = 1000

PERFIS = {
    "omissao": {"container": "pgvector", "port": 5432, "scales": SCALES, "replicas": REPLICATES,
                "maintenance_work_mem": "1GB", "sufixo": ""},
    "afinado": {"container": "pgvector-tuned", "port": 5433, "scales": [1_000_000], "replicas": REPLICATES,
                "maintenance_work_mem": "2GB", "sufixo": "_afinado",
                "esperado": {"shared_buffers": "2GB", "effective_cache_size": "6GB",
                             "maintenance_work_mem": "2GB"}},
    "controlo": {"container": "pgvector", "port": 5432, "scales": [1_000_000], "replicas": REPLICATES,
                 "maintenance_work_mem": "1GB", "sufixo": "_controlo",
                 "esperado": {"shared_buffers": "128MB"}},
    # Células que completam o 2x2 (shared_buffers x maintenance_work_mem)
    "buffers": {"container": "pgvector-tuned", "port": 5433, "scales": [1_000_000], "replicas": 3,
                "maintenance_work_mem": "1GB", "sufixo": "_buffers",
                "esperado": {"shared_buffers": "2GB"}},
    "mwm": {"container": "pgvector", "port": 5432, "scales": [1_000_000], "replicas": 3,
            "maintenance_work_mem": "2GB", "sufixo": "_mwm",
            "esperado": {"shared_buffers": "128MB"}},
}
PERFIL = PERFIS["omissao"]
EF_SEARCH = None        # None: só ef_search = 64, sem a coluna ef_search (como no benchmark de base)

METRIC_CONFIG = {
    "l2":     {"hnsw_ops": "vector_l2_ops", "query_op": "<->", "gt_dir": os.path.join(BASE_DIR, "sift/gt"),
               "normalize": False, "results_file": os.path.join(BASE_DIR, "results_pgvector_l2.csv")},
    "cosine": {"hnsw_ops": "vector_cosine_ops", "query_op": "<=>", "gt_dir": os.path.join(BASE_DIR, "sift/gt_cosine"),
               "normalize": True, "results_file": os.path.join(BASE_DIR, "results_pgvector_cosine.csv")},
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

    def resultados(self, repouso, fase_consultas="consultas"):
        constr = [v for f, v in self.amostras if f == "construcao"] or [repouso]
        consul = [v for f, v in self.amostras if f == fase_consultas] or [repouso]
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


def ligar():
    conn = psycopg2.connect(host="127.0.0.1", port=PERFIL["port"], dbname="vectordb", user="postgres", password="postgres")
    # Numa base de dados nova a extensão ainda não existe, e register_vector falha sem ela
    with conn.cursor() as c:
        c.execute("CREATE EXTENSION IF NOT EXISTS vector;")
    conn.commit()
    register_vector(conn)
    return conn, conn.cursor()


def normalize(v):
    n = np.linalg.norm(v, axis=1, keepdims=True); n[n == 0] = 1
    return v / n


def calculate_recall(results, gt, k=10):
    return sum(len(set(results[i]) & set(gt[i][:k])) for i in range(len(results))) / (len(results) * k)


def confirmar_parametros(cur):
    """No perfil afinado, para se o servidor não tiver os valores esperados."""
    for nome, valor in PERFIL.get("esperado", {}).items():
        cur.execute("SHOW {};".format(nome))
        atual = cur.fetchone()[0]
        print("  {} = {}".format(nome, atual))
        if atual != valor:
            raise SystemExit("{} é {} no servidor; esperado {}. Confirmar o contentor {}.".format(
                nome, atual, valor, PERFIL["container"]))


def run_bench(metric):
    cfg = METRIC_CONFIG[metric]
    container_name = PERFIL["container"]
    sufixo_ef = "" if EF_SEARCH is None else (
        "_ef{}".format(EF_SEARCH[0]) if len(EF_SEARCH) == 1 else "_ef_varrimento")
    valores_ef = [64] if EF_SEARCH is None else EF_SEARCH
    results_file = cfg["results_file"].replace(".csv", PERFIL["sufixo"] + sufixo_ef + ".csv")
    # Fora do benchmark de base, regista o maintenance_work_mem da sessão e os avisos do CREATE INDEX
    registar = PERFIL["sufixo"] != ""
    avisos_file = results_file.replace(".csv", "_avisos.txt")
    if registar:
        open(avisos_file, "w").close()
    conn, cur = ligar()
    cur.execute("CREATE EXTENSION IF NOT EXISTS vector;"); conn.commit()
    confirmar_parametros(cur)
    query_vecs = np.load(QUERY_FILE).astype(np.float32)
    if cfg["normalize"]:
        query_vecs = normalize(query_vecs)
    sql = f"SELECT id FROM sift_bench ORDER BY embedding {cfg['query_op']} %s::vector LIMIT 10;"

    with open(results_file, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["Replicate", "Scale", "Ingest_Time_s", "Index_Build_s", "Ready_Time_s",
                "RAM_Baseline_GB", "RAM_Build_Peak_GB", "RAM_Query_Avg_GB",
                "p50_ms", "p95_ms", "p99_ms", "QPS", "Recall@10"]
                + (["MWM_sessao", "Aviso_grafo_fora_memoria"] if registar else [])
                + (["ef_search"] if EF_SEARCH is not None else []))
        for r in range(1, PERFIL["replicas"] + 1):
            print(f"\n=== RÉPLICA {r} ===")
            cur.close(); conn.close()
            reiniciar_contentor(container_name, lambda: ligar()[0].close() is None)
            conn, cur = ligar()
            for n in PERFIL["scales"]:
                vecs = np.load(os.path.join(BASE_DIR, f"sift/subsets/sift_base_{n}.npy")).astype(np.float32)
                gt = np.load(os.path.join(cfg["gt_dir"], f"gt_{n}.npy"))
                if cfg["normalize"]:
                    vecs = normalize(vecs)

                # apagar a tabela anterior antes de medir o repouso
                cur.execute("DROP TABLE IF EXISTS sift_bench;"); conn.commit()
                repouso = medir_repouso(container_name)
                cur.execute("CREATE TABLE sift_bench (id SERIAL PRIMARY KEY, embedding vector(128));"); conn.commit()

                monitor = DockerMonitor(container_name); monitor.start()
                t0 = time.perf_counter()
                execute_values(cur, "INSERT INTO sift_bench (embedding) VALUES %s",
                               [(v.tolist(),) for v in vecs], page_size=INSERT_PAGE_SIZE)
                conn.commit()
                t1 = time.perf_counter()
                cur.execute("SET maintenance_work_mem = '{}';".format(PERFIL["maintenance_work_mem"]))
                # O confirmar_parametros mostra o valor do servidor; este é o da sessão, o que o CREATE INDEX usa
                cur.execute("SHOW maintenance_work_mem;")
                mwm_sessao = cur.fetchone()[0]
                if registar and mwm_sessao != PERFIL["maintenance_work_mem"]:
                    raise SystemExit("maintenance_work_mem na sessão é {}; esperado {}.".format(
                        mwm_sessao, PERFIL["maintenance_work_mem"]))
                del conn.notices[:]      # o psycopg2 guarda aqui as mensagens NOTICE do servidor
                cur.execute(f"CREATE INDEX ON sift_bench USING hnsw (embedding {cfg['hnsw_ops']}) "
                            f"WITH (m = 16, ef_construction = 200);")
                avisos = [a.strip() for a in conn.notices]
                fora_memoria = int(any("no longer fits" in a for a in avisos))
                cur.execute("ANALYZE sift_bench;"); conn.commit()
                t2 = time.perf_counter()

                cur.execute("SET enable_seqscan = off;"); conn.commit()
                for ef in valores_ef:
                    cur.execute("SET hnsw.ef_search = {};".format(int(ef))); conn.commit()
                    if ef != valores_ef[0]:
                        monitor.fase = "aquecimento"   # no primeiro valor fica como no benchmark de base
                    for q in query_vecs[:WARMUP_QUERIES]:
                        cur.execute(sql, (q.tolist(),)); cur.fetchall()
                    monitor.fase = "consultas_{}".format(ef)
                    lat, res = [], []
                    for q in query_vecs:
                        ta = time.perf_counter()
                        cur.execute(sql, (q.tolist(),))
                        rows = cur.fetchall()
                        lat.append(time.perf_counter() - ta)
                        res.append([row[0] - 1 for row in rows])   # ids do PostgreSQL começam em 1
                    if EF_SEARCH is not None:
                        time.sleep(0.6)   # pelo menos uma amostra de memória nesta fase

                    pico, media = monitor.resultados(repouso, "consultas_{}".format(ef))
                    lat_ms = np.array(lat) * 1000
                    p50, p95, p99 = np.percentile(lat_ms, [50, 95, 99])
                    qps = len(query_vecs) / np.sum(lat)
                    rec = calculate_recall(res, gt)
                    writer.writerow([r, n, f"{t1-t0:.4f}", f"{t2-t1:.4f}", f"{t2-t0:.4f}",
                                     f"{repouso:.4f}", f"{pico:.4f}", f"{media:.4f}",
                                     f"{p50:.4f}", f"{p95:.4f}", f"{p99:.4f}", f"{qps:.2f}", f"{rec:.4f}"]
                                    + ([mwm_sessao, fora_memoria] if registar else [])
                                    + ([ef] if EF_SEARCH is not None else []))
                    f.flush()
                    print(f"  N={n} ef_search={ef}: ingestão {t1-t0:.1f}s + índice {t2-t1:.1f}s | p50={p50:.2f}ms "
                          f"QPS={qps:.0f} Recall={rec:.4f} | RAM pico +{pico:.2f} GB, consultas +{media:.2f} GB")
                monitor.stop(); monitor.join()
                if registar:
                    with open(avisos_file, "a") as fa:
                        fa.write("Réplica {} | maintenance_work_mem na sessão = {}\n".format(r, mwm_sessao))
                        fa.write("\n".join(avisos) + "\n" if avisos else "(sem avisos no CREATE INDEX)\n")
                    print("  maintenance_work_mem na sessão = {} | grafo fora de memória: {}".format(
                        mwm_sessao, "sim" if fora_memoria else "não"))
                    for a in avisos:
                        print("  " + a.replace("\n", " | "))
    cur.close(); conn.close()
    print("\nBenchmark concluído -> {}".format(results_file))
    if registar:
        print("Avisos do CREATE INDEX -> {}".format(avisos_file))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--metric", choices=["l2", "cosine"], required=True)
    p.add_argument("--perfil", choices=list(PERFIS), default="omissao",
                   help="afinado: só 1M, contra o pgvector-tuned; controlo: só 1M, contra o pgvector por omissão; "
                        "buffers e mwm: as outras duas células do 2x2 (3 réplicas)")
    p.add_argument("--ef-search", type=int, nargs="+",
                   help="valores de ef_search a medir em cada réplica, sobre o mesmo índice (por omissão só 64)")
    p.add_argument("--replicas", type=int, help="número de réplicas (por omissão, o do perfil)")
    args = p.parse_args()
    PERFIL = dict(PERFIS[args.perfil])
    if args.replicas:
        PERFIL["replicas"] = args.replicas
    EF_SEARCH = args.ef_search
    run_bench(args.metric)
