"""
Qdrant com a coleção num único segmento com dados, a 1 000 000 de vetores.

Compara as 10 réplicas do benchmark de base repetido com --segmentos 1 com as do
Qdrant na configuração por omissão, do pgvector e do ChromaDB, no tempo até a
coleção estar pronta, na latência p50 e p95, no throughput sequencial e no
Recall@10, nas duas métricas (30 testes). Usa o teste U de Mann-Whitney
bilateral, com o p-valor exato por permutação (o Recall@10 tem réplicas com
valores iguais; sem empates, coincide com o teste exato do scipy), a correção de
Holm sobre os 30 testes, o delta de Cliff e o estimador de Hodges-Lehmann
(Qdrant com um segmento menos o outro motor).

Entrada: results_qdrant_<metrica>_1seg.csv, results_qdrant_<metrica>.csv,
         results_pgvector_<metrica>.csv, results_chromadb_<metrica>.csv
Saída:   testes_qdrant_segmentos.csv

Uso: python analise_qdrant_segmentos.py [pasta dos results_*.csv]
"""
import csv
import itertools
import os
import sys

import numpy as np
from scipy.stats import rankdata

PASTA = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
ESCALA = 1000000
MEDIDAS = ["Ready_Time_s", "p50_ms", "p95_ms", "QPS", "Recall@10"]
OUTROS = [("Qdrant (por omissão)", "results_qdrant_{}.csv"),
          ("pgvector", "results_pgvector_{}.csv"),
          ("ChromaDB", "results_chromadb_{}.csv")]


def ler(ficheiro, coluna):
    with open(os.path.join(PASTA, ficheiro)) as f:
        return np.array([float(r[coluna]) for r in csv.DictReader(f) if int(r["Scale"]) == ESCALA])


def mann_whitney_exato(a, b):
    r = rankdata(np.concatenate([a, b]))
    n1, n = len(a), len(a) + len(b)
    divisoes = np.array(list(itertools.combinations(range(n), n1)))
    u_todas = r[divisoes].sum(axis=1) - n1 * (n1 + 1) / 2
    u = r[:n1].sum() - n1 * (n1 + 1) / 2
    media = n1 * len(b) / 2
    return u, float(np.mean(np.abs(u_todas - media) >= np.abs(u - media) - 1e-9))


def cliff_delta(a, b):
    return (np.sum(a[:, None] > b[None, :]) - np.sum(a[:, None] < b[None, :])) / (len(a) * len(b))


def holm(pvalores):
    ajust = np.empty(len(pvalores))
    acumulado = 0.0
    for k, i in enumerate(np.argsort(pvalores)):
        acumulado = max(acumulado, min(1.0, (len(pvalores) - k) * pvalores[i]))
        ajust[i] = acumulado
    return ajust


linhas = []
for metrica in ["l2", "cosine"]:
    for nome, ficheiro in OUTROS:
        for medida in MEDIDAS:
            seg = ler("results_qdrant_{}_1seg.csv".format(metrica), medida)
            outro = ler(ficheiro.format(metrica), medida)
            u, p = mann_whitney_exato(seg, outro)
            linhas.append({
                "Metrica": metrica, "Comparacao": "Qdrant 1 segmento vs " + nome, "Medida": medida,
                "N_1seg": len(seg), "N_outro": len(outro),
                "Mediana_1seg": np.median(seg), "Mediana_outro": np.median(outro),
                "U": u, "p": p, "Cliff_delta": cliff_delta(seg, outro),
                "Hodges_Lehmann": float(np.median((seg[:, None] - outro[None, :]).ravel())),
            })

for linha, ph in zip(linhas, holm(np.array([l["p"] for l in linhas]))):
    linha["p_Holm"] = ph

with open(os.path.join(PASTA, "testes_qdrant_segmentos.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(linhas[0]))
    w.writeheader()
    for l in linhas:
        w.writerow({k: round(float(v), 6) if isinstance(v, (float, np.floating)) else v for k, v in l.items()})
        print("{} {} {}: {:.4g} vs {:.4g} | delta {:+.2f} | p Holm = {:.6f}".format(
            l["Metrica"], l["Comparacao"], l["Medida"], l["Mediana_1seg"], l["Mediana_outro"],
            l["Cliff_delta"], l["p_Holm"]))
