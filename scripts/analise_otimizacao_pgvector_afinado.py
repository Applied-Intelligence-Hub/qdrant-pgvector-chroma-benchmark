"""
Otimização paramétrica do pgvector com a memória dimensionada (Secção 4.1.9): ef_search que iguala o
Recall@10 do Qdrant, no protocolo da otimização paramétrica (1 000 consultas,
m = 16, ef_construction = 200).

Lê as réplicas resultados_otimizacao_pgvector_<M>_afinado_rep<N>.csv
(otimizacao_pgvector.py --perfil afinado) e, para comparação no mesmo
protocolo, as réplicas do Qdrant resultados_otimizacao_qdrant_<M>_rep<N>.csv
(Secção 4.1.4, m = 16 e ef_search = 64). Para cada ef_search mostra a mediana, o
mínimo e o máximo do Recall@10 e do p50, e indica o menor ef_search cujo
Recall@10 mediano chega ao limiar (por omissão 98,83%, o Recall@10 do Qdrant no
benchmark de base). Indica também o menor ef_search que chega ao Recall@10 do
Qdrant neste protocolo.

Com 3 réplicas de cada lado, o menor p exato do Mann-Whitney é 0,1, por isso
não se faz teste: a comparação é descritiva (medianas e intervalos).

Saída: resumo_otimizacao_pgvector_afinado_<M>.csv

Uso: python analise_otimizacao_pgvector_afinado.py [--metric L2] [--pasta .] [--pasta-qdrant results/optimization]
     python analise_otimizacao_pgvector_afinado.py --metric L2 --pasta results/pgvector_sensitivity
"""
import argparse
import csv
import glob
import os
import re

import numpy as np

p = argparse.ArgumentParser()
p.add_argument("--metric", choices=["L2", "Cosine"], default="L2")
p.add_argument("--pasta", default=os.getcwd(), help="pasta com os CSV do pgvector afinado")
p.add_argument("--pasta-qdrant", default=os.path.join("results", "optimization"),
               help="pasta com as réplicas da otimização do Qdrant")
p.add_argument("--limiar", type=float, default=98.83, help="Recall@10 a atingir, em %%")
args = p.parse_args()


def ler(padrao):
    linhas = []
    # só _rep<N>.csv: deixa de fora, por exemplo, o _rep1_descartada.csv da otimização do Qdrant
    for f in sorted(f for f in glob.glob(padrao) if re.search(r"_rep\d+\.csv$", f)):
        with open(f) as fh:
            for r in csv.DictReader(fh):
                r["_ficheiro"] = os.path.basename(f)
                linhas.append(r)
    return linhas


def resumo(valores):
    v = np.array(valores, dtype=float)
    return np.median(v), v.min(), v.max()


pg = ler(os.path.join(args.pasta, f"resultados_otimizacao_pgvector_{args.metric}_afinado_rep*.csv"))
if not pg:
    raise SystemExit("Sem ficheiros resultados_otimizacao_pgvector_{}_afinado_rep*.csv em {}".format(args.metric, args.pasta))
qd = [r for r in ler(os.path.join(args.pasta_qdrant, f"resultados_otimizacao_qdrant_{args.metric}_rep*.csv"))
      if r["m"] == "16" and r["ef_search"] == "64"]

linhas = []
print("pgvector afinado, m = 16, {} ({} réplicas)".format(args.metric, len({r["_ficheiro"] for r in pg})))
for ef in sorted({int(r["ef_search"]) for r in pg if r["m"] == "16"}):
    sel = [r for r in pg if r["m"] == "16" and int(r["ef_search"]) == ef]
    rec, p50 = resumo([r["Recall_10"] for r in sel]), resumo([r["p50_ms"] for r in sel])
    linhas.append({"Motor": "pgvector_afinado", "Metrica": args.metric, "m": 16, "ef_search": ef, "N": len(sel),
                   "Recall_mediana": rec[0], "Recall_min": rec[1], "Recall_max": rec[2],
                   "p50_mediana_ms": p50[0], "p50_min_ms": p50[1], "p50_max_ms": p50[2]})
    print("  ef_search {:>4} | n={} | Recall@10 {:.2f}% ({:.2f}-{:.2f}) | p50 {:.2f} ms ({:.2f}-{:.2f})".format(
        ef, len(sel), *rec, *p50))

if qd:
    rec, p50 = resumo([r["Recall_10"] for r in qd]), resumo([r["p50_ms"] for r in qd])
    linhas.append({"Motor": "qdrant", "Metrica": args.metric, "m": 16, "ef_search": 64, "N": len(qd),
                   "Recall_mediana": rec[0], "Recall_min": rec[1], "Recall_max": rec[2],
                   "p50_mediana_ms": p50[0], "p50_min_ms": p50[1], "p50_max_ms": p50[2]})
    print("\nQdrant, m = 16, ef_search = 64, mesmo protocolo (n={}) | Recall@10 {:.2f}% ({:.2f}-{:.2f}) | "
          "p50 {:.2f} ms ({:.2f}-{:.2f})".format(len(qd), *rec, *p50))
else:
    print("\n(Sem réplicas do Qdrant em {}: comparação no mesmo protocolo não feita.)".format(args.pasta_qdrant))


def menor_ef(limiar):
    for l in linhas:
        if l["Motor"] == "pgvector_afinado" and l["Recall_mediana"] >= limiar:
            return l
    return None


print()
for rotulo, limiar in [("limiar pedido", args.limiar)] + (
        [("Recall@10 do Qdrant neste protocolo", linhas[-1]["Recall_mediana"])] if qd else []):
    l = menor_ef(limiar)
    if l is None:
        print("Nenhum ef_search chega a {:.2f}% ({}): alargar o varrimento.".format(limiar, rotulo))
        continue
    texto = "Menor ef_search com Recall@10 >= {:.2f}% ({}): {} -> Recall@10 {:.2f}%, p50 {:.2f} ms".format(
        limiar, rotulo, l["ef_search"], l["Recall_mediana"], l["p50_mediana_ms"])
    if qd:
        q = linhas[-1]["p50_mediana_ms"]
        texto += " | Qdrant {:.2f} ms ({:+.1f}%)".format(q, 100 * (l["p50_mediana_ms"] - q) / q)
    print(texto)

saida = os.path.join(args.pasta, "resumo_otimizacao_pgvector_afinado_{}.csv".format(args.metric))
with open(saida, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(linhas[0])); w.writeheader()
    for l in linhas:
        w.writerow({k: round(v, 4) if isinstance(v, float) else v for k, v in l.items()})
print("\n-> " + saida)
