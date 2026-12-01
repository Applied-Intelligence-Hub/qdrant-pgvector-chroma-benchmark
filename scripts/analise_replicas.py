"""
Resumo das três réplicas da otimização paramétrica, do profiling de RAM e do
consumo de disco: mediana, mínimo e máximo por motor, métrica e configuração.

Entrada (ficheiros com o sufixo _rep<N>.csv, N = 1 a 3):
  <results>/optimization/resultados_otimizacao_<motor>_<Métrica>_rep<N>.csv
  <results>/ram_profiling/ram_<motor>_<métrica>_rep<N>.csv
  <results>/disk/disk_<motor>_<métrica>_rep<N>.csv
Saída, nas mesmas pastas:
  replicas_otimizacao.csv, replicas_ram.csv, replicas_disco.csv

Uso: python analise_replicas.py [pasta results]
"""
import csv
import os
import sys

import numpy as np

RESULTS = sys.argv[1] if len(sys.argv) > 1 else "results"
MOTORES = ["qdrant", "pgvector", "chromadb"]
REPLICAS = [1, 2, 3]


def resumo(valores):
    return [round(float(np.median(valores)), 2), round(min(valores), 2), round(max(valores), 2)]


def escrever(pasta, nome, cabecalho, linhas):
    with open(os.path.join(RESULTS, pasta, nome), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cabecalho)
        w.writerows(linhas)
    print("{}: {} linhas".format(nome, len(linhas)))


# Otimização paramétrica: Recall@10 e p50 por configuração
linhas = []
for motor in MOTORES:
    for metrica in ["L2", "Cosine"]:
        configs = {}
        for n in REPLICAS:
            caminho = os.path.join(RESULTS, "optimization",
                                   "resultados_otimizacao_{}_{}_rep{}.csv".format(motor, metrica, n))
            with open(caminho) as f:
                for r in csv.DictReader(f):
                    chave = (int(r["m"]), int(r["ef_search"]))
                    configs.setdefault(chave, []).append((float(r["Recall_10"]), float(r["p50_ms"])))
        for (m, ef), v in sorted(configs.items()):
            linhas.append([motor, metrica, m, ef, len(v)] + resumo([x[0] for x in v]) + resumo([x[1] for x in v]))
escrever("optimization", "replicas_otimizacao.csv",
         ["Motor", "Metrica", "m", "ef_search", "N", "Recall_mediana", "Recall_min", "Recall_max",
          "p50_mediana_ms", "p50_min_ms", "p50_max_ms"], linhas)

# Profiling de RAM: acréscimos em relação ao repouso (primeira leitura)
linhas = []
for motor in MOTORES:
    for metrica in ["l2", "cosine"]:
        pico, fim, dur = [], [], []
        for n in REPLICAS:
            with open(os.path.join(RESULTS, "ram_profiling", "ram_{}_{}_rep{}.csv".format(motor, metrica, n))) as f:
                serie = [(float(r["Tempo_Segundos"]), float(r["RAM_MB"])) for r in csv.DictReader(f)]
            ram = [x[1] for x in serie]
            pico.append(max(ram) - ram[0])
            fim.append(ram[-1] - ram[0])
            dur.append(serie[-1][0])
        linhas.append([motor, metrica, len(pico)] + resumo(pico) + resumo(fim) + resumo(dur))
escrever("ram_profiling", "replicas_ram.csv",
         ["Motor", "Metrica", "N", "Pico_acrescimo_mediana_MiB", "Pico_acrescimo_min_MiB", "Pico_acrescimo_max_MiB",
          "Fim_acrescimo_mediana_MiB", "Fim_acrescimo_min_MiB", "Fim_acrescimo_max_MiB",
          "Duracao_mediana_s", "Duracao_min_s", "Duracao_max_s"], linhas)

# Disco: total sem o WAL
COLUNA_TOTAL = {"qdrant": "Total_sem_WAL_MB", "chromadb": "Total_sem_WAL_MB", "pgvector": "Total_MB"}
COLUNA_WAL = {"qdrant": "WAL_MB", "chromadb": "WAL_MB", "pgvector": "WAL_cluster_MB"}
linhas = []
for motor in MOTORES:
    for metrica in ["l2", "cosine"]:
        total, wal = [], []
        for n in REPLICAS:
            with open(os.path.join(RESULTS, "disk", "disk_{}_{}_rep{}.csv".format(motor, metrica, n))) as f:
                r = next(csv.DictReader(f))
            total.append(float(r[COLUNA_TOTAL[motor]]))
            wal.append(float(r[COLUNA_WAL[motor]]))
        linhas.append([motor, metrica, len(total)] + resumo(total) + resumo(wal))
escrever("disk", "replicas_disco.csv",
         ["Motor", "Metrica", "N", "Total_mediana_MiB", "Total_min_MiB", "Total_max_MiB",
          "WAL_mediana_MiB", "WAL_min_MiB", "WAL_max_MiB"], linhas)
