"""
Comparação dos dois protocolos de indexação do Qdrant a 100 000 vetores.

Compara o tempo total (Ready_Time_s) das 10 réplicas do benchmark de base com
as do mesmo ensaio repetido com o protocolo do ensaio de lote
(benchmark_base_qdrant.py --protocolo lote). Usa o mesmo procedimento do
analise_estatistica.py: Mann-Whitney U exato e bilateral, correção de Holm
(aqui sobre 2 testes, um por métrica), delta de Cliff e Hodges-Lehmann.

Entrada: results_qdrant_<metrica>.csv, results_qdrant_<metrica>_protocolo_lote.csv
Saída:   testes_protocolo_lote.csv

Uso: python analise_protocolo_lote.py [pasta dos results_*.csv]
"""
import csv
import os
import sys

import numpy as np
from scipy.stats import mannwhitneyu

PASTA = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
ESCALA = "100000"
COLUNA = "Ready_Time_s"


def ler(ficheiro):
    with open(os.path.join(PASTA, ficheiro)) as f:
        return np.array([float(r[COLUNA]) for r in csv.DictReader(f) if r["Scale"] == ESCALA])


def cliff_delta(a, b):
    return (np.sum(a[:, None] > b[None, :]) - np.sum(a[:, None] < b[None, :])) / (len(a) * len(b))


def hodges_lehmann(a, b):
    return float(np.median((a[:, None] - b[None, :]).ravel()))


def holm(pvalores):
    m = len(pvalores)
    ajust = np.empty(m)
    acumulado = 0.0
    for k, i in enumerate(np.argsort(pvalores)):
        acumulado = max(acumulado, min(1.0, (m - k) * pvalores[i]))
        ajust[i] = acumulado
    return ajust


linhas = []
for metrica in ["l2", "cosine"]:
    base = ler(f"results_qdrant_{metrica}.csv")
    lote = ler(f"results_qdrant_{metrica}_protocolo_lote.csv")
    u, p = mannwhitneyu(lote, base, alternative="two-sided", method="exact")
    linhas.append({
        "Metrica": metrica, "N_base": len(base), "N_lote": len(lote),
        "Mediana_base_s": np.median(base), "Min_base_s": base.min(), "Max_base_s": base.max(),
        "Mediana_lote_s": np.median(lote), "Min_lote_s": lote.min(), "Max_lote_s": lote.max(),
        "Diferenca_s": np.median(lote) - np.median(base),
        "Diferenca_pct": 100 * (np.median(lote) - np.median(base)) / np.median(base),
        "U": u, "p": p, "Cliff_delta": cliff_delta(lote, base), "Hodges_Lehmann_s": hodges_lehmann(lote, base),
    })

for linha, ph in zip(linhas, holm(np.array([l["p"] for l in linhas]))):
    linha["p_Holm"] = ph

with open(os.path.join(PASTA, "testes_protocolo_lote.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(linhas[0]))
    w.writeheader()
    for linha in linhas:
        w.writerow({k: round(v, 4) if isinstance(v, float) else v for k, v in linha.items()})
        print(linha["Metrica"], "base {:.2f} s | lote {:.2f} s | dif {:+.2f} s ({:+.1f}%) | p = {:.4f} | p Holm = {:.4f}".format(
            linha["Mediana_base_s"], linha["Mediana_lote_s"], linha["Diferenca_s"], linha["Diferenca_pct"], linha["p"], linha["p_Holm"]))
