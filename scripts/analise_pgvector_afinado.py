"""
Comparação do pgvector afinado com o pgvector por omissão e com o Qdrant, a
1 000 000 de vetores.

Usa as 10 réplicas de cada motor na escala de 1M: results_pgvector_<m>.csv
(omissão), results_pgvector_<m>_afinado.csv, results_qdrant_<m>.csv (benchmark
de base, qdrant-client) e, se existir, results_qdrant_<m>_http.csv (Secção 4.1.1). Para a latência p50 e p95, nas duas métricas, aplica o
mesmo procedimento do analise_estatistica.py: Mann-Whitney U exato e bilateral,
correção de Holm (sobre os 8 testes, ou 12 com o Qdrant por HTTP direto), delta de Cliff e Hodges-Lehmann.
Resume também os tempos de indexação e a razão entre as latências medianas.

Se existir results_pgvector_<m>_controlo.csv (pgvector por omissão a 1M, medido
no mesmo período que o afinado), compara também o controlo com a campanha
original, para verificar que as condições não mudaram, e o afinado com o
controlo. Estes testes formam uma família à parte, com a sua correção de Holm.

Os ficheiros do benchmark de base (results_pgvector_<m>.csv e results_qdrant_*.csv)
são procurados na pasta indicada e, se não estiverem lá, em ../benchmark_base,
como na estrutura do repositório (results/pgvector_sensitivity e results/benchmark_base).

Saída: testes_pgvector_afinado.csv (e testes_pgvector_controlo.csv, se houver controlo)

Uso: python analise_pgvector_afinado.py [pasta dos results_*.csv]
     python analise_pgvector_afinado.py results/pgvector_sensitivity
"""
import csv
import os
import sys

import numpy as np
from scipy.stats import mannwhitneyu

PASTA = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
ESCALA = "1000000"


def caminho(ficheiro):
    p = os.path.join(PASTA, ficheiro)
    alt = os.path.join(PASTA, "..", "benchmark_base", ficheiro)
    return alt if not os.path.exists(p) and os.path.exists(alt) else p


def ler(ficheiro, coluna):
    with open(caminho(ficheiro)) as f:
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


FICHEIROS = {
    "pgvector_omissao": "results_pgvector_{}.csv",
    "pgvector_afinado": "results_pgvector_{}_afinado.csv",
    "qdrant": "results_qdrant_{}.csv",
    "qdrant_http": "results_qdrant_{}_http.csv",
}
# O Qdrant por HTTP direto (Secção 4.1.1) entra se os ficheiros existirem
if not all(os.path.exists(caminho(FICHEIROS["qdrant_http"].format(m))) for m in ["l2", "cosine"]):
    del FICHEIROS["qdrant_http"]
CONTRA = [c for c in ["pgvector_omissao", "qdrant", "qdrant_http"] if c in FICHEIROS]

print("Medianas a 1M de vetores (10 réplicas)")
for metrica in ["l2", "cosine"]:
    for nome, padrao in FICHEIROS.items():
        ficheiro = padrao.format(metrica)
        resumo = ["{} {:.2f}".format(c, np.median(ler(ficheiro, c)))
                  for c in ["Ingest_Time_s", "Index_Build_s", "Ready_Time_s", "p50_ms", "p95_ms", "QPS", "Recall@10"]]
        print("  {:<7} {:<17} n={} | {}".format(metrica, nome, len(ler(ficheiro, "p50_ms")), " | ".join(resumo)))
    q = np.median(ler(FICHEIROS["qdrant"].format(metrica), "p50_ms"))
    o = np.median(ler(FICHEIROS["pgvector_omissao"].format(metrica), "p50_ms"))
    a = np.median(ler(FICHEIROS["pgvector_afinado"].format(metrica), "p50_ms"))
    print("  {:<7} razão p50 pgvector/Qdrant: omissão {:.2f}x, afinado {:.2f}x".format(metrica, o / q, a / q))

linhas = []
for metrica in ["l2", "cosine"]:
    for contra in CONTRA:
        for coluna in ["p50_ms", "p95_ms"]:
            afinado = ler(FICHEIROS["pgvector_afinado"].format(metrica), coluna)
            outro = ler(FICHEIROS[contra].format(metrica), coluna)
            u, p = mannwhitneyu(afinado, outro, alternative="two-sided", method="exact")
            linhas.append({
                "Metrica": metrica, "Comparacao": "pgvector_afinado vs " + contra, "Medida": coluna,
                "N_afinado": len(afinado), "N_outro": len(outro),
                "Mediana_afinado_ms": np.median(afinado), "Min_afinado_ms": afinado.min(), "Max_afinado_ms": afinado.max(),
                "Mediana_outro_ms": np.median(outro), "Min_outro_ms": outro.min(), "Max_outro_ms": outro.max(),
                "Diferenca_ms": np.median(afinado) - np.median(outro),
                "Diferenca_pct": 100 * (np.median(afinado) - np.median(outro)) / np.median(outro),
                "U": u, "p": p, "Cliff_delta": cliff_delta(afinado, outro),
                "Hodges_Lehmann_ms": float(np.median((afinado[:, None] - outro[None, :]).ravel())),
            })

for linha, ph in zip(linhas, holm(np.array([l["p"] for l in linhas]))):
    linha["p_Holm"] = ph

print("\nTestes (Mann-Whitney exato, Holm sobre {} testes)".format(len(linhas)))
with open(os.path.join(PASTA, "testes_pgvector_afinado.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(linhas[0]))
    w.writeheader()
    for l in linhas:
        w.writerow({k: round(v, 6) if isinstance(v, float) else v for k, v in l.items()})
        print("  {} {} {}: afinado {:.2f} ms | outro {:.2f} ms | dif {:+.2f} ms ({:+.1f}%) | p Holm = {:.6f}".format(
            l["Metrica"], l["Comparacao"], l["Medida"], l["Mediana_afinado_ms"], l["Mediana_outro_ms"],
            l["Diferenca_ms"], l["Diferenca_pct"], l["p_Holm"]))


# Ensaio de controlo (opcional)
CONTROLO = "results_pgvector_{}_controlo.csv"
METRICAS_CONTROLO = [m for m in ["l2", "cosine"] if os.path.exists(caminho(CONTROLO.format(m)))]
if METRICAS_CONTROLO:
    linhas = []
    for metrica in METRICAS_CONTROLO:
        for a_nome, b_nome in [("controlo", "pgvector_omissao"), ("pgvector_afinado", "controlo")]:
            for coluna in ["p50_ms", "p95_ms"]:
                fa = CONTROLO.format(metrica) if a_nome == "controlo" else FICHEIROS[a_nome].format(metrica)
                fb = CONTROLO.format(metrica) if b_nome == "controlo" else FICHEIROS[b_nome].format(metrica)
                a, b = ler(fa, coluna), ler(fb, coluna)
                u, p = mannwhitneyu(a, b, alternative="two-sided", method="exact")
                linhas.append({"Metrica": metrica, "Comparacao": a_nome + " vs " + b_nome, "Medida": coluna,
                               "Mediana_a_ms": np.median(a), "Mediana_b_ms": np.median(b),
                               "Diferenca_pct": 100 * (np.median(a) - np.median(b)) / np.median(b),
                               "U": u, "p": p, "Cliff_delta": cliff_delta(a, b)})
    for linha, ph in zip(linhas, holm(np.array([l["p"] for l in linhas]))):
        linha["p_Holm"] = ph
    print("\nControlo (Mann-Whitney exato, Holm sobre {} testes)".format(len(linhas)))
    with open(os.path.join(PASTA, "testes_pgvector_controlo.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]))
        w.writeheader()
        for l in linhas:
            w.writerow({k: round(v, 6) if isinstance(v, float) else v for k, v in l.items()})
            print("  {} {} {}: {:.2f} ms | {:.2f} ms | dif {:+.1f}% | p Holm = {:.6f}".format(
                l["Metrica"], l["Comparacao"], l["Medida"], l["Mediana_a_ms"], l["Mediana_b_ms"],
                l["Diferenca_pct"], l["p_Holm"]))
else:
    print("\n(Sem ficheiros de controlo: comparação com o controlo não calculada.)")
