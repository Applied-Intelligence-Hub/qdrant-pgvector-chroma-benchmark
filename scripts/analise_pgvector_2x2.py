"""
Desenho 2x2 do pgvector a 1 000 000 de vetores, em L2 (Secção 4.1.9): separa o
efeito do shared_buffers e o do maintenance_work_mem na indexação, na latência
e na memória.

                         maintenance_work_mem 1 GB      maintenance_work_mem 2 GB
  shared_buffers 128 MB  controlo (10 réplicas)         mwm (3 réplicas)
  shared_buffers 2 GB    buffers (3 réplicas)           afinado (10 réplicas)

Ficheiros: results_pgvector_<m>_{controlo,mwm,buffers,afinado}.csv
(benchmark_base_pgvector.py --perfil ...). Mostra as medianas de cada célula e
compara as células que diferem num só parâmetro (efeito de cada parâmetro com o
outro fixo): Mann-Whitney U exato e bilateral, correção de Holm por medida
(4 comparações), delta de Cliff. Com 3 contra 10 réplicas, o menor p possível é
2/286 = 0,007; com 3 contra 3 seria 0,1, por isso as células novas são sempre
comparadas com uma das de 10 réplicas.

Saída: testes_pgvector_2x2_<m>.csv

Uso: python analise_pgvector_2x2.py [pasta] [--metric l2]
"""
import argparse
import csv
import os

import numpy as np
from scipy.stats import mannwhitneyu

p = argparse.ArgumentParser()
p.add_argument("pasta", nargs="?", default=os.getcwd())
p.add_argument("--metric", choices=["l2", "cosine"], default="l2")
args = p.parse_args()

CELULAS = {
    "controlo": ("128MB", "1GB"),
    "mwm":      ("128MB", "2GB"),
    "buffers":  ("2GB",   "1GB"),
    "afinado":  ("2GB",   "2GB"),
}
# Pares que diferem num só parâmetro: (efeito, célula com o valor alto, célula com o valor baixo)
PARES = [
    ("maintenance_work_mem 1->2 GB, shared_buffers 128 MB", "mwm", "controlo"),
    ("maintenance_work_mem 1->2 GB, shared_buffers 2 GB",   "afinado", "buffers"),
    ("shared_buffers 128 MB->2 GB, maintenance_work_mem 1 GB", "buffers", "controlo"),
    ("shared_buffers 128 MB->2 GB, maintenance_work_mem 2 GB", "afinado", "mwm"),
]
MEDIDAS = ["Index_Build_s", "p50_ms", "p95_ms", "QPS", "RAM_Build_Peak_GB", "RAM_Query_Avg_GB", "Recall@10"]


def ler(celula):
    f = os.path.join(args.pasta, "results_pgvector_{}_{}.csv".format(args.metric, celula))
    with open(f) as fh:
        linhas = [r for r in csv.DictReader(fh) if r["Scale"] == "1000000"]
    dados = {m: np.array([float(r[m]) for r in linhas]) for m in MEDIDAS}
    dados["aviso"] = [r.get("Aviso_grafo_fora_memoria", "") for r in linhas]
    return dados


def cliff_delta(a, b):
    return (np.sum(a[:, None] > b[None, :]) - np.sum(a[:, None] < b[None, :])) / (len(a) * len(b))


def holm(pvalores):
    ajust = np.empty(len(pvalores)); acumulado = 0.0
    for k, i in enumerate(np.argsort(pvalores)):
        acumulado = max(acumulado, min(1.0, (len(pvalores) - k) * pvalores[i]))
        ajust[i] = acumulado
    return ajust


dados = {c: ler(c) for c in CELULAS}

print("Medianas por célula ({}, 1M de vetores)".format(args.metric))
print("  {:<9} {:>6} {:>5} {:>3} | {}".format("célula", "s_buf", "mwm", "n", " | ".join("{:>9}".format(m[:9]) for m in MEDIDAS)))
for c, (sb, mwm) in CELULAS.items():
    d = dados[c]
    print("  {:<9} {:>6} {:>5} {:>3} | {}".format(c, sb, mwm, len(d["p50_ms"]),
          " | ".join("{:>9.3f}".format(np.median(d[m])) for m in MEDIDAS)))
    avisos = [a for a in d["aviso"] if a != ""]
    if avisos:
        print("            grafo fora de memória no CREATE INDEX: {} de {} réplicas".format(
            sum(int(a) for a in avisos), len(avisos)))

linhas = []
for medida in MEDIDAS:
    bloco = []
    for efeito, alto, baixo in PARES:
        a, b = dados[alto][medida], dados[baixo][medida]
        u, pv = mannwhitneyu(a, b, alternative="two-sided", method="exact")
        bloco.append({"Metrica": args.metric, "Medida": medida, "Efeito": efeito,
                      "Celula_a": alto, "Celula_b": baixo, "N_a": len(a), "N_b": len(b),
                      "Mediana_a": np.median(a), "Mediana_b": np.median(b),
                      "Diferenca": np.median(a) - np.median(b),
                      "Diferenca_pct": 100 * (np.median(a) - np.median(b)) / np.median(b) if np.median(b) else float("nan"),
                      "U": u, "p": pv, "Cliff_delta": cliff_delta(a, b)})
    for l, ph in zip(bloco, holm(np.array([l["p"] for l in bloco]))):
        l["p_Holm"] = ph
    linhas += bloco

print("\nEfeito de cada parâmetro com o outro fixo (Mann-Whitney exato, Holm sobre as 4 comparações de cada medida)")
for medida in MEDIDAS:
    print("  " + medida)
    for l in [l for l in linhas if l["Medida"] == medida]:
        print("    {:<56} {:>9.3f} -> {:>9.3f} ({:+7.1f}%) | p Holm = {:.4f} | Cliff {:+.2f}".format(
            l["Efeito"], l["Mediana_b"], l["Mediana_a"], l["Diferenca_pct"], l["p_Holm"], l["Cliff_delta"]))

saida = os.path.join(args.pasta, "testes_pgvector_2x2_{}.csv".format(args.metric))
with open(saida, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(linhas[0])); w.writeheader()
    for l in linhas:
        w.writerow({k: round(v, 6) if isinstance(v, float) else v for k, v in l.items()})
print("\n-> " + saida)
