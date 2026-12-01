"""
Tempo no servidor vs. latência no cliente do pgvector, nas duas configurações
(Secções 4.1.2 e 4.1.9: substitui o diagnostico_pgvector.py).

O diagnostico_pgvector.py original corria o EXPLAIN ANALYZE logo a seguir à
mesma consulta, quando as páginas de que ela precisa já tinham sido trazidas
para os shared_buffers pela execução anterior. O tempo do servidor foi, por
isso, medido num estado de cache diferente do do benchmark. Este script mede
cada consulta uma só vez em cada passagem, e cada passagem começa do mesmo
estado: reinício do contentor e aquecimento com os mesmos 5 000 vetores da base
(o protocolo da latência detalhada). São três passagens, com as mesmas 10 000
consultas:

  A  latência no cliente, sem mais nada (como no benchmark);
  B  EXPLAIN (ANALYZE, BUFFERS, TIMING OFF) com track_io_timing = on: tempo de
     planeamento e de execução, blocos encontrados nos shared_buffers (hit),
     blocos pedidos ao sistema operativo (read) e o tempo gasto nessas leituras;
  C  latência no cliente com log_min_duration_statement = 0 na sessão: o
     PostgreSQL regista no log a duração total de cada instrução no servidor
     (análise, planeamento, execução e envio das linhas). A latência no cliente
     desta passagem inclui o custo de escrever o log, por isso a latência de
     referência é a da passagem A.

Os parâmetros de sessão (track_io_timing, log_min_duration_statement) não
alteram a configuração do contentor. No fim de cada passagem regista a memória
do contentor separada como no cgroup (anon, file, active_file, inactive_file,
shmem), para mostrar quanto dos dados estava na cache do sistema operativo e
quanto nos shared_buffers.

Tabela: disk_test_<metrica> (a mesma do diagnóstico original). Se não existir
no contentor (por exemplo, no pgvector-tuned), é criada com 1M de vetores,
m = 16, ef_construction = 200 e o maintenance_work_mem do perfil (1 GB por
omissão, 2 GB no afinado), com --construir.

Saídas: diagnostico_pgvector_servidor_<metrica>_<perfil>.csv (uma linha por consulta)
        diagnostico_pgvector_servidor_<metrica>_<perfil>_resumo.csv (medianas e memória por passagem)

Uso: python diagnostico_pgvector_servidor.py --metric l2 --perfil omissao
     python diagnostico_pgvector_servidor.py --metric l2 --perfil afinado --construir
"""
import argparse
import csv
import re
import time
import uuid

import docker
import numpy as np
import psycopg2
from psycopg2.extras import execute_values

PERFIS = {
    "omissao": {"container": "pgvector", "port": 5432, "shared_buffers": "128MB", "maintenance_work_mem": "1GB"},
    "afinado": {"container": "pgvector-tuned", "port": 5433, "shared_buffers": "2GB", "maintenance_work_mem": "2GB"},
}

p = argparse.ArgumentParser()
p.add_argument("--metric", choices=["l2", "cosine"], required=True)
p.add_argument("--perfil", choices=list(PERFIS), required=True)
p.add_argument("--construir", action="store_true", help="cria a tabela disk_test_<metrica> se não existir")
args = p.parse_args()
PERFIL = PERFIS[args.perfil]
TABLE = f"disk_test_{args.metric}"
OP = "<->" if args.metric == "l2" else "<=>"
OPS = "vector_l2_ops" if args.metric == "l2" else "vector_cosine_ops"
SQL = f"SELECT id FROM {TABLE} ORDER BY embedding {OP} %s::vector LIMIT 10;"
SAIDA = f"diagnostico_pgvector_servidor_{args.metric}_{args.perfil}"
cliente_docker = docker.from_env()


def normalizar(x):
    n = np.linalg.norm(x, axis=1, keepdims=True); n[n == 0] = 1
    return x / n


def ligar():
    conn = psycopg2.connect(dbname="vectordb", user="postgres", password="postgres", host="127.0.0.1",
                            port=PERFIL["port"], options="-c hnsw.ef_search=64")
    conn.autocommit = True
    return conn


def reiniciar():
    cliente_docker.containers.get(PERFIL["container"]).restart()
    for _ in range(120):
        try:
            return ligar()
        except Exception:
            time.sleep(1)
    raise SystemExit("O contentor {} não ficou pronto após o reinício.".format(PERFIL["container"]))


def memoria():
    """Memória do contentor em GiB, separada como no memory.stat do cgroup."""
    ms = cliente_docker.containers.get(PERFIL["container"]).stats(stream=False)["memory_stats"]
    st = ms.get("stats", {})
    gib = lambda v: round(v / 1024 ** 3, 4)
    return {"usage": gib(ms["usage"]), "docker_stats": gib(ms["usage"] - st.get("inactive_file", 0)),
            **{k: gib(st.get(k, 0)) for k in ["anon", "file", "active_file", "inactive_file", "shmem"]}}


queries = np.load("sift/sift_query.npy")[:10_000].astype(np.float32)
base = np.load("sift/subsets/sift_base_1000000.npy", mmap_mode="r")
idx = np.random.default_rng(42).choice(base.shape[0], 5_000, replace=False)
warmup = np.asarray(base[np.sort(idx)], dtype=np.float32)
if args.metric == "cosine":
    queries, warmup = normalizar(queries), normalizar(warmup)

# --- Confirmar a configuração e a tabela ---
conn = ligar(); cur = conn.cursor()
cur.execute("SHOW shared_buffers;")
sb = cur.fetchone()[0]
print(f"[{args.perfil} {args.metric}] contentor {PERFIL['container']}, shared_buffers = {sb}")
if sb != PERFIL["shared_buffers"]:
    raise SystemExit(f"shared_buffers é {sb}; esperado {PERFIL['shared_buffers']}.")
cur.execute("SELECT to_regclass(%s) IS NOT NULL;", (TABLE,))
if not cur.fetchone()[0]:
    if not args.construir:
        raise SystemExit(f"A tabela {TABLE} não existe neste contentor. Correr de novo com --construir.")
    print(f"A criar {TABLE} com 1M de vetores (maintenance_work_mem = {PERFIL['maintenance_work_mem']})...", flush=True)
    vecs = base.astype(np.float32)
    if args.metric == "cosine":
        vecs = normalizar(vecs)
    cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")
    cur.execute(f"CREATE TABLE {TABLE} (id SERIAL PRIMARY KEY, embedding vector(128));")
    execute_values(cur, f"INSERT INTO {TABLE} (embedding) VALUES %s",
                   [(v.tolist(),) for v in vecs], page_size=1000)
    cur.execute("SET maintenance_work_mem = '{}';".format(PERFIL["maintenance_work_mem"]))
    t0 = time.perf_counter()
    cur.execute(f"CREATE INDEX ON {TABLE} USING hnsw (embedding {OPS}) WITH (m = 16, ef_construction = 200);")
    cur.execute(f"ANALYZE {TABLE};")
    print("  índice criado em {:.0f} s".format(time.perf_counter() - t0))
    for n in conn.notices:
        print("  " + n.strip().replace("\n", " | "))
cur.execute("SELECT pg_relation_size(%s), pg_indexes_size(%s);", (TABLE, TABLE))
tam_tabela, tam_indices = cur.fetchone()
print("  tabela {:.0f} MiB, índices {:.0f} MiB".format(tam_tabela / 2 ** 20, tam_indices / 2 ** 20))
cur.execute("EXPLAIN " + SQL, (queries[0].tolist(),))
if "Index Scan" not in " ".join(r[0] for r in cur.fetchall()):
    raise SystemExit("O planeador não usa o índice HNSW.")
conn.close()


def preparar(passagem):
    conn = reiniciar(); cur = conn.cursor()
    print(f"[{args.perfil} {args.metric}] passagem {passagem}: reinício e aquecimento (5 000 vetores)...", flush=True)
    for v in warmup:
        cur.execute(SQL, (v.tolist(),)); cur.fetchall()
    return conn, cur


resultados = {i: {"Consulta": i} for i in range(len(queries))}
memoria_passagem = {}

# --- A: latência no cliente ---
conn, cur = preparar("A")
for i, v in enumerate(queries):
    t0 = time.perf_counter()
    cur.execute(SQL, (v.tolist(),)); cur.fetchall()
    resultados[i]["Cliente_A_ms"] = round((time.perf_counter() - t0) * 1000, 4)
memoria_passagem["A"] = memoria()
conn.close()

# --- B: EXPLAIN (ANALYZE, BUFFERS) com track_io_timing ---
conn, cur = preparar("B")
cur.execute("SET track_io_timing = on;")
for i, v in enumerate(queries):
    t0 = time.perf_counter()
    cur.execute("EXPLAIN (ANALYZE, BUFFERS, TIMING OFF, FORMAT JSON) " + SQL, (v.tolist(),))
    plano = cur.fetchone()[0]
    cliente = (time.perf_counter() - t0) * 1000
    plano = plano[0] if isinstance(plano, list) else plano
    topo = plano["Plan"]          # o nó de topo (Limit) soma os blocos dos nós de baixo
    resultados[i].update({
        "Cliente_B_ms": round(cliente, 4),
        "Planeamento_ms": round(plano["Planning Time"], 4),
        "Execucao_ms": round(plano["Execution Time"], 4),
        "Blocos_hit": topo.get("Shared Hit Blocks", 0),
        "Blocos_lidos": topo.get("Shared Read Blocks", 0),
        "Leitura_IO_ms": round(topo.get("I/O Read Time", topo.get("Shared I/O Read Time", 0.0)), 4),
        "Planeamento_blocos_lidos": plano.get("Planning", {}).get("Shared Read Blocks", 0),
    })
memoria_passagem["B"] = memoria()
conn.close()

# --- C: duração total no servidor pelo log ---
conn, cur = preparar("C")
marcador = "diag_" + uuid.uuid4().hex
cur.execute("SET log_min_duration_statement = 0;")
cur.execute("SELECT %s;", (marcador,))
for i, v in enumerate(queries):
    t0 = time.perf_counter()
    cur.execute(SQL, (v.tolist(),)); cur.fetchall()
    resultados[i]["Cliente_C_ms"] = round((time.perf_counter() - t0) * 1000, 4)
cur.execute("SET log_min_duration_statement = -1;")
memoria_passagem["C"] = memoria()
conn.close()

log = cliente_docker.containers.get(PERFIL["container"]).logs().decode("utf-8", "replace")
log = log[log.rfind(marcador):]
duracoes = [float(m.group(1)) for m in re.finditer(r"duration: ([\d.]+) ms\s+statement: SELECT id FROM " + TABLE, log)]
if len(duracoes) != len(queries):
    print(f"AVISO: {len(duracoes)} durações no log, esperadas {len(queries)}. A coluna Servidor_log_ms fica vazia.")
else:
    for i, d in enumerate(duracoes):
        resultados[i]["Servidor_log_ms"] = d

# --- Saídas ---
linhas = [resultados[i] for i in range(len(queries))]
colunas = ["Consulta", "Cliente_A_ms", "Cliente_B_ms", "Planeamento_ms", "Execucao_ms", "Blocos_hit",
           "Blocos_lidos", "Leitura_IO_ms", "Planeamento_blocos_lidos", "Cliente_C_ms", "Servidor_log_ms"]
with open(SAIDA + ".csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=colunas, restval="")
    w.writeheader(); w.writerows(linhas)


def mediana(c):
    v = [l[c] for l in linhas if c in l]
    return float(np.median(v)) if v else float("nan")


servidor_explain = float(np.median([l["Planeamento_ms"] + l["Execucao_ms"] for l in linhas]))
resumo = {
    "Perfil": args.perfil, "Metrica": args.metric, "shared_buffers": sb,
    "Tabela_MiB": round(tam_tabela / 2 ** 20, 1), "Indices_MiB": round(tam_indices / 2 ** 20, 1),
    "Cliente_A_p50_ms": mediana("Cliente_A_ms"), "Cliente_C_p50_ms": mediana("Cliente_C_ms"),
    "Servidor_log_p50_ms": mediana("Servidor_log_ms"),
    "Planeamento_p50_ms": mediana("Planeamento_ms"), "Execucao_p50_ms": mediana("Execucao_ms"),
    "Servidor_EXPLAIN_p50_ms": servidor_explain,
    "Blocos_hit_p50": mediana("Blocos_hit"), "Blocos_lidos_p50": mediana("Blocos_lidos"),
    "Blocos_lidos_total": int(sum(l["Blocos_lidos"] for l in linhas)),
    "Consultas_com_leituras_pct": round(100 * np.mean([l["Blocos_lidos"] > 0 for l in linhas]), 2),
    "Leitura_IO_p50_ms": mediana("Leitura_IO_ms"),
    "Leitura_IO_total_s": round(sum(l["Leitura_IO_ms"] for l in linhas) / 1000, 3),
}
for passagem, mem in memoria_passagem.items():
    for k, v in mem.items():
        resumo[f"Mem_{passagem}_{k}_GiB"] = v
with open(SAIDA + "_resumo.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(resumo)); w.writeheader(); w.writerow(resumo)

print(f"\nMedianas ({args.perfil}, {args.metric}):")
print(f"  cliente (A) {resumo['Cliente_A_p50_ms']:.2f} ms | servidor pelo log (C) {resumo['Servidor_log_p50_ms']:.2f} ms "
      f"| servidor pelo EXPLAIN (B) {servidor_explain:.2f} ms "
      f"(planeamento {resumo['Planeamento_p50_ms']:.2f} + execução {resumo['Execucao_p50_ms']:.2f})")
print(f"  blocos por consulta: {resumo['Blocos_hit_p50']:.0f} nos shared_buffers, {resumo['Blocos_lidos_p50']:.0f} pedidos ao SO "
      f"| consultas com leituras: {resumo['Consultas_com_leituras_pct']:.1f}% | tempo de leitura (mediana) {resumo['Leitura_IO_p50_ms']:.3f} ms")
print(f"  cliente com log (C) {resumo['Cliente_C_p50_ms']:.2f} ms (custo do log face a A: "
      f"{resumo['Cliente_C_p50_ms'] - resumo['Cliente_A_p50_ms']:+.2f} ms)")
m = memoria_passagem["A"]
print(f"  memória após A: docker stats {m['docker_stats']:.2f} GiB | anon {m['anon']:.2f} | shmem {m['shmem']:.2f} "
      f"| file {m['file']:.2f} (active {m['active_file']:.2f}, inactive {m['inactive_file']:.2f})")
print(f"Feito -> {SAIDA}.csv e {SAIDA}_resumo.csv")
