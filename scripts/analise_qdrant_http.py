"""
Comparação do Qdrant consultado pelo qdrant-client e por pedidos HTTP diretos,
a 1 000 000 de vetores.

Compara as 10 réplicas do benchmark de base (qdrant-client) com as do mesmo
ensaio repetido com --cliente http, na latência p50 e p95, nas duas métricas.
Usa o mesmo procedimento do analise_estatistica.py: Mann-Whitney U exato e
bilateral, correção de Holm (aqui sobre os 4 testes), delta de Cliff e
Hodges-Lehmann.

Entrada: results_qdrant_<metrica>.csv, results_qdrant_<metrica>_http.csv
Saída:   testes_qdrant_http.csv

Uso: python analise_qdrant_http.py [pasta dos results_*.csv]
"""
import csv
import os
import sys

import numpy as np
from scipy.stats import mannwhitneyu

PASTA = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
ESCALA = "1000000"


def ler(ficheiro, coluna):
    with open(os.path.join(PASTA, ficheiro)) as f:
        return np.array([float(r[coluna]) for r in csv.DictReader(f) if r["Scale"] == ESCALA])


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
    for coluna in ["p50_ms", "p95_ms"]:
        cli = ler("results_qdrant_{}.csv".format(metrica), coluna)
        http = ler("results_qdrant_{}_http.csv".format(metrica), coluna)
        u, p = mannwhitneyu(http, cli, alternative="two-sided", method="exact")
        linhas.append({
            "Metrica": metrica, "Medida": coluna, "N_client": len(cli), "N_http": len(http),
            "Mediana_client_ms": np.median(cli), "Min_client_ms": cli.min(), "Max_client_ms": cli.max(),
            "Mediana_http_ms": np.median(http), "Min_http_ms": http.min(), "Max_http_ms": http.max(),
            "Diferenca_ms": np.median(http) - np.median(cli),
            "Diferenca_pct": 100 * (np.median(http) - np.median(cli)) / np.median(cli),
            "U": u, "p": p, "Cliff_delta": cliff_delta(http, cli),
            "Hodges_Lehmann_ms": float(np.median((http[:, None] - cli[None, :]).ravel())),
        })

for linha, ph in zip(linhas, holm(np.array([l["p"] for l in linhas]))):
    linha["p_Holm"] = ph

with open(os.path.join(PASTA, "testes_qdrant_http.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(linhas[0]))
    w.writeheader()
    for l in linhas:
        w.writerow({k: round(v, 6) if isinstance(v, float) else v for k, v in l.items()})
        print("{} {}: qdrant-client {:.2f} ms | HTTP {:.2f} ms | dif {:+.2f} ms ({:+.1f}%) | p Holm = {:.6f}".format(
            l["Metrica"], l["Medida"], l["Mediana_client_ms"], l["Mediana_http_ms"],
            l["Diferenca_ms"], l["Diferenca_pct"], l["p_Holm"]))
