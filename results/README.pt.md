# Resultados: dicionário de dados

[English](README.md) | **Português**

Ficheiros CSV finais da tese, numa pasta por ensaio. Todos os valores do Capítulo 4 vêm destes ficheiros.
Os nomes dos ficheiros e das colunas estão em português ou em inglês, tal como os scripts os escrevem; esta página explica cada coluna e a sua unidade.

Convenções: `<motor>` é `qdrant`, `chromadb` ou `pgvector`; `<métrica>` é `l2` ou `cosine` (`L2` ou `Cosine` nalguns nomes de ficheiros).
Os nomes das colunas usam MB e GB, como os scripts os escrevem; são unidades binárias (2^20 e 2^30 bytes), que a tese apresenta como MiB e GiB. Separador decimal: ponto.

---

## `benchmark_base/` — *Benchmark* de base (Secção 4.1.1)

| Ficheiro | Produzido por | Usado em |
|---|---|---|
| `results_<motor>_<métrica>.csv` | `benchmark_base_<motor>.py` | Origem das medianas e dos testes abaixo |
| `results_qdrant_<métrica>_protocolo_lote.csv` | `benchmark_base_qdrant.py --protocolo lote` | Tabela 4.3 (mesmas colunas, só a escala de 100 000) |
| `results_qdrant_<métrica>_http.csv` | `benchmark_base_qdrant.py --cliente http` | Linha "Qdrant (HTTP direto)" das Tabelas 4.1 e 4.2 (mesmas colunas, só a escala de 1 000 000; a inserção e a indexação são as do *benchmark* de base) |
| `results_qdrant_<métrica>_1seg.csv` | `benchmark_base_qdrant.py --segmentos 1` | Tabela 4.4 (mesmas colunas, só a escala de 1 000 000, mais a coluna `Segments`: número de segmentos da coleção depois da indexação) |
| `medianas_base_<métrica>.csv` | `analise_estatistica.py` | Tabelas 4.1 e 4.2; Tabelas de síntese 4.36 e 4.37 |
| `testes_base.csv` | `analise_estatistica.py` | Tabelas 4.5 e 4.6 |
| `testes_protocolo_lote.csv` | `analise_protocolo_lote.py` | Tabela 4.3 |
| `testes_qdrant_http.csv` | `analise_qdrant_http.py` | Comparação do Qdrant consultado pelo `qdrant-client` e por pedidos HTTP diretos a um milhão de vetores (Secções 4.1.2 e 5.6) |
| `testes_qdrant_segmentos.csv` | `analise_qdrant_segmentos.py` | Tabela 4.4 (Qdrant com um único segmento com dados contra o Qdrant por omissão, o pgvector e o ChromaDB) |

**`results_<motor>_<métrica>.csv`** — uma linha por réplica (10) e escala (de 100 a 1 000 000 vetores):

| Coluna | Significado | Unidade |
|---|---|---|
| `Replicate` | Número da réplica | — |
| `Scale` | Número de vetores na coleção | vetores |
| `Ingest_Time_s` | Tempo de envio dos vetores | s |
| `Index_Build_s` | Tempo de construção do índice HNSW depois da inserção (vazio no ChromaDB, que atualiza o índice durante a inserção) | s |
| `Ready_Time_s` | Tempo até a coleção estar pronta a pesquisar (inserção + índice) | s |
| `RAM_Baseline_GB` | Memória do contentor em repouso, antes da inserção | GiB |
| `RAM_Build_Peak_GB` | Pico de memória durante a inserção e a construção do índice, acima do repouso | GiB |
| `RAM_Query_Avg_GB` | Memória média durante as consultas, acima do repouso | GiB |
| `p50_ms`, `p95_ms`, `p99_ms` | Percentis da latência das 10 000 consultas | ms |
| `QPS` | *Throughput* sequencial | consultas/s |
| `Recall@10` | Fração dos 10 vizinhos verdadeiros devolvidos | 0–1 |

**`medianas_base_<métrica>.csv`** — as mesmas colunas, com a mediana das 10 réplicas por motor (`Motor`) e escala.

**`testes_base.csv`** — uma linha por métrica, escala, par de motores e estatística:

| Coluna | Significado |
|---|---|
| `Metrica`, `Scale` | Métrica e escala |
| `Par` | Par comparado, na forma "A vs B" |
| `Estatistica` | Estatística comparada nas 10 réplicas (`p50_ms` ou `p95_ms`) |
| `Mediana_A`, `Mediana_B` | Mediana das 10 réplicas de cada motor (ms) |
| `U`, `p` | Estatística U do teste de Mann-Whitney exato e o respetivo valor-p bilateral |
| `p_Holm` | Valor-p depois da correção de Holm sobre os 60 testes |
| `Cliff_delta` | Delta de Cliff (tamanho do efeito, de −1 a 1; negativo significa que A é mais rápido) |
| `HL_ms` | Estimativa de Hodges-Lehmann da diferença A − B (ms) |
| `Mais_rapido` | Motor com a mediana mais baixa |

**`testes_protocolo_lote.csv`** — uma linha por métrica, com a comparação do tempo total (`Ready_Time_s`) do Qdrant a 100 000 vetores nos dois protocolos de indexação: `N_base` e `N_lote` (réplicas), `Mediana_*_s`, `Min_*_s` e `Max_*_s` (mediana, mínimo e máximo de cada protocolo, s), `Diferenca_s` e `Diferenca_pct` (lote − base), `U`, `p`, `Cliff_delta`, `Hodges_Lehmann_s` e `p_Holm` (correção de Holm sobre os 2 testes).

**`testes_qdrant_http.csv`** — uma linha por métrica e estatística (`Medida`: `p50_ms` ou `p95_ms`), com a comparação das 10 réplicas com o `qdrant-client` e com pedidos HTTP diretos: `N_client`, `N_http`, `Mediana_*_ms`, `Min_*_ms`, `Max_*_ms`, `Diferenca_ms` e `Diferenca_pct` (http − client), `U`, `p`, `Cliff_delta`, `Hodges_Lehmann_ms` e `p_Holm` (sobre os 4 testes).

**`testes_qdrant_segmentos.csv`** — uma linha por métrica, comparação e medida (`Ready_Time_s`, `p50_ms`, `p95_ms`, `QPS` e `Recall@10`), com a comparação das 10 réplicas do Qdrant com um único segmento com dados e as do Qdrant por omissão, do pgvector e do ChromaDB: `N_1seg`, `N_outro`, `Mediana_1seg`, `Mediana_outro`, `U`, `p` (exato), `Cliff_delta`, `Hodges_Lehmann` (um segmento − outro, nas unidades da medida) e `p_Holm` (sobre os 30 testes).

---

## `latency/` — Latência detalhada e diagnósticos (Secção 4.1.2)

| Ficheiro | Produzido por | Usado em |
|---|---|---|
| `latencias_<motor>_<métrica>.csv` | `latencia_<motor>.py` | Figuras 4.1 e 4.2 |
| `latencias_<motor>_<métrica>_resumo.csv` | `latencia_<motor>.py` | Tabelas 4.7 e 4.8 |
| `latencias_qdrant_<métrica>_keepalive.csv`, `latencias_qdrant_<métrica>_keepalive_resumo.csv` | `latencia_qdrant.py --keepalive` | Linha "Cliente qdrant-client com keep-alive" da Tabela 4.9: o cliente reutiliza as ligações (`limits=httpx.Limits(max_keepalive_connections=20)`) |
| `latencias_qdrant_<métrica>_controlo.csv`, `latencias_qdrant_<métrica>_controlo_resumo.csv` | `latencia_qdrant.py --sufixo _controlo` | Controlo do teste do *keep-alive*: o cliente por omissão medido de novo na mesma sessão (Secção 4.1.2) |
| `diagnostico_qdrant_<métrica>.csv` | `diagnostico_qdrant.py` | Tabela 4.9 |
| `diagnostico_pgvector_<métrica>.csv` | `diagnostico_pgvector.py` | Diagnóstico original, substituído pelo seguinte (mantido para referência) |
| `diagnostico_pgvector_servidor_<métrica>_<perfil>.csv` | `diagnostico_pgvector_servidor.py` | Tabela 4.10 (`omissao`); Tabela 4.34 (`omissao` e `afinado`) |
| `diagnostico_pgvector_servidor_<métrica>_<perfil>_resumo.csv` | `diagnostico_pgvector_servidor.py` | As mesmas tabelas: medianas e memória do contentor em cada passagem |
| `diagnostico_pedido_vazio_<motor>_<métrica>.csv` | `diagnostico_pedido_vazio.py` | Tabela 4.11 |

| Ficheiro | Colunas |
|---|---|
| `latencias_*.csv` | `Replica` (1–5), `Query_ID` (1–10 000), `Latency_ms` (latência de cada consulta, medida no cliente) |
| `latencias_*_resumo.csv` | `Motor`, `Metrica`, `Replica`, os percentis de `p10` a `p99_9` e o `Max` (ms), e a `Skewness` (assimetria) e a `Kurtosis` (curtose) da distribuição de cada réplica |
| `diagnostico_qdrant_*.csv` | `Replica`, `Query_ID`, `Cliente_ms` (latência de um pedido HTTP direto, no cliente), `Servidor_ms` (tempo de pesquisa indicado pelo Qdrant na resposta) |
| `diagnostico_pgvector_<métrica>.csv` | `Consulta` (número da consulta), `Cliente_ms` (latência no cliente), `Planeamento_ms` e `Execucao_ms` (tempo de planeamento e de execução no PostgreSQL, obtido com `EXPLAIN ANALYZE`) |
| `diagnostico_pgvector_servidor_*.csv` (sem `_resumo`) | Uma linha por consulta (10 000) e três passagens, cada uma depois de um reinício e do mesmo aquecimento: `Cliente_A_ms` (latência no cliente, passagem A, a de referência); `Cliente_B_ms`, `Planeamento_ms`, `Execucao_ms`, `Blocos_hit` (blocos encontrados nos `shared_buffers`), `Blocos_lidos` (blocos pedidos ao sistema operativo), `Leitura_IO_ms` (tempo dessas leituras, `track_io_timing`) e `Planeamento_blocos_lidos` (passagem B, `EXPLAIN (ANALYZE, BUFFERS, TIMING OFF)`); `Cliente_C_ms` e `Servidor_log_ms` (passagem C: latência no cliente e duração total da instrução no servidor, registada com `log_min_duration_statement`) |
| `diagnostico_pgvector_servidor_*_resumo.csv` | `Perfil`, `Metrica`, `shared_buffers`, `Tabela_MiB` e `Indices_MiB` (tamanho da tabela e dos seus índices); as medianas das colunas acima (`*_p50_ms`, `Blocos_*_p50`), `Servidor_EXPLAIN_p50_ms` (mediana de planeamento + execução), `Blocos_lidos_total`, `Consultas_com_leituras_pct` e `Leitura_IO_total_s`; a memória do contentor no fim de cada passagem (`Mem_A_*`, `Mem_B_*`, `Mem_C_*`, GiB): `usage`, `docker_stats` (usage − inactive_file) e os valores `anon`, `file`, `active_file`, `inactive_file` e `shmem` do *cgroup* |
| `diagnostico_pedido_vazio_*.csv` | `Replica` (1–3), `Consulta` (1–10 000), `Pesquisa_ms` (latência de uma consulta, por pedidos HTTP diretos no Qdrant e no ChromaDB e pelo `psycopg2` no pgvector), `Vazio_ms` (latência do pedido vazio enviado logo antes: `GET /` no Qdrant, `/api/v2/heartbeat` no ChromaDB, `SELECT 1` no pgvector), `Servidor_ms` (tempo da consulta no servidor, quando conhecido: o campo `time` da resposta do Qdrant e a duração da instrução registada pelo PostgreSQL; vazio no ChromaDB) |

O tempo no servidor do ChromaDB na Tabela 4.11 é a mediana de `Pesquisa_ms` menos a mediana de `Vazio_ms`. No Qdrant e no pgvector, a mesma estimativa excede o tempo medido no servidor em 0,23 a 0,34 ms.

---

## `ram_profiling/` — Perfil de RAM (Secção 4.1.3)

| Ficheiro | Produzido por | Usado em |
|---|---|---|
| `ram_<motor>_<métrica>.csv` | `monitorizar_ram.py` com `ram_inserir_<motor>.py` | Figura 4.3, Tabelas 4.12 e 4.13; Tabelas de síntese 4.36 e 4.37 |
| `ram_<motor>_<métrica>_rep<N>.csv` | O mesmo, três réplicas adicionais | Tabela 4.14 |
| `ram_qdrant_l2_execucao_inicial.csv` | `monitorizar_ram.py` com `ram_inserir_qdrant.py` | Primeira execução do Qdrant em L2 (acréscimo máximo de 1,29 GiB), citada na Secção 4.1.3 |
| `replicas_ram.csv` | `analise_replicas.py` | Tabela 4.14 |

Colunas: `Tempo_Segundos` (tempo desde o início do registo, s) e `RAM_MB` (memória do contentor indicada pelo `docker stats`, ou seja, a memória total menos a *cache* de ficheiros inativa, MB). A primeira linha é o valor em repouso; os acréscimos indicados na tese são calculados em relação a ela.

**`replicas_ram.csv`** — uma linha por motor e métrica: `N` (réplicas) e a mediana, o mínimo e o máximo do acréscimo máximo (`Pico_acrescimo_*_MiB`), do acréscimo no fim do registo (`Fim_acrescimo_*_MiB`) e da sua duração (`Duracao_*_s`).

---

## `optimization/` — Otimização paramétrica (Secção 4.1.4)

| Ficheiro | Produzido por | Usado em |
|---|---|---|
| `resultados_otimizacao_<motor>_<Métrica>.csv` | `otimizacao_<motor>.py` | Tabelas 4.15 e 4.16, Figura 4.4; comparação com *recall* igualado, Tabela 4.18 |
| `resultados_otimizacao_<motor>_<Métrica>_rep<N>.csv` | `otimizacao_<motor>.py --m ... --replica N` | Tabela 4.17 (valores de `m` selecionados, três réplicas) |
| `resultados_otimizacao_qdrant_L2_rep1_descartada.csv` | `otimizacao_qdrant.py --m 16 24 --replica 1` | Réplica descartada e repetida (Secção 4.1.4): com `m=24`, latência mediana de cerca de 25 ms e *Recall@10* acima das outras réplicas |
| `replicas_otimizacao.csv` | `analise_replicas.py` | Tabela 4.17 |
| `leitura_8gib/` | ver abaixo | Secção 4.1.4, leitura de cerca de 8 GiB do Qdrant numa execução anterior |

| Coluna | Significado | Unidade |
|---|---|---|
| `DB`, `Metric` | Motor e métrica | — |
| `m`, `ef_search` | Parâmetros do HNSW testados (`ef_construction` = 200) | — |
| `Recall_10` | *Recall@10* em 1 000 consultas | % |
| `p50_ms` | Latência mediana nas mesmas consultas | ms |
| `Total_GB` | Memória total do contentor | GiB |
| `Anon_GB` | Memória anónima (reservada pelo processo) | GiB |
| `File_GB` | *Cache* de ficheiros atribuída ao contentor | GiB |
| `Shmem_GB` | Memória partilhada (os `shared_buffers` do PostgreSQL) | GiB |

A "memória própria" das tabelas da tese é a `Anon_GB` (mais a `Shmem_GB`, no pgvector).

**`replicas_otimizacao.csv`** — uma linha por motor, métrica, `m` e `ef_search`: `N` (réplicas) e a mediana, o mínimo e o máximo do `Recall_10` (`Recall_*`, %) e do `p50_ms` (`p50_*_ms`). O `analise_replicas.py` só lê os ficheiros terminados em `_rep<N>.csv`, pelo que a réplica descartada fica de fora.

**`leitura_8gib/`** — a otimização do Qdrant medida com as formas de ler a memória do contentor de versões anteriores do script, usadas na Secção 4.1.4 para explicar uma leitura de cerca de 8 GiB. As colunas de `DB` a `p50_ms` são as de cima; `RAM_GB` é a leitura da memória de cada versão, em GiB:

| Ficheiro | Produzido por | Conteúdo |
|---|---|---|
| `resultados_otimizacao_qdrant_<Métrica>_execucao_anterior.csv` | versão anterior do `otimizacao_qdrant.py` | Registo da execução anterior: `RAM_GB` entre 7,989 e 7,999 GiB nas 18 configurações, 99,9% do limite de 8 GiB do contentor |
| `resultados_otimizacao_qdrant_<Métrica>_memoria_apos_reinicio.csv` | `otimizacao_qdrant_memoria_apos_reinicio.py` | `RAM_GB`: memória total do contentor (`usage` do *cgroup*) depois de um reinício, com duas outras coleções de um milhão de vetores na instância; `Anon_GB`, `File_GB` e `Shmem_GB` decompõem-na. O ficheiro de Cosseno tem também a mesma leitura antes do reinício (`RAM_antes_reinicio_GB`, `Anon_antes_GB`, `File_antes_GB`); o de L2 foi escrito antes de estas colunas serem acrescentadas |
| `resultados_otimizacao_qdrant_<Métrica>_memoria_sem_reinicio.csv` | `otimizacao_qdrant_memoria_sem_reinicio.py` | `RAM_GB`: memória total logo a seguir à indexação, sem reinício e com a coleção em memória; `Anon_GB`, `File_GB`, `Active_file_GB` e `Inactive_file_GB` decompõem-na |

---

## `batch_insertion/` — Inserção em lote (Secção 4.1.5)

| Ficheiro | Produzido por | Usado em |
|---|---|---|
| `resultados_batch_<motor>_<Métrica>.csv` | `lote_inserir_<motor>.py` | Tabelas 4.19 e 4.20, Figuras 4.5 e 4.6; Tabelas de síntese 4.36 e 4.37 |
| `diagnostico_serializacao_pgvector.csv` | `diagnostico_serializacao_pgvector.py` | Texto da Secção 4.1.5 |

**`resultados_batch_*.csv`** — uma linha por tamanho de lote e réplica (3):

| Coluna | Significado | Unidade |
|---|---|---|
| `Batch_Size` | Tamanho de lote pedido | vetores |
| `Pedido_efetivo` | Tamanho de cada pedido efetivamente enviado (limitado no Qdrant e no ChromaDB) | vetores |
| `Replica` | Número da réplica | — |
| `Ingestao_s` | Tempo de envio dos 100 000 vetores | s |
| `Indexacao_s` | Tempo de construção do índice (Qdrant e pgvector) | s |
| `Primeira_consulta_s` | Tempo de uma primeira consulta depois da inserção (ChromaDB, para garantir que a coleção já está pesquisável) | s |
| `Total_s` | Tempo até a coleção estar pronta a pesquisar | s |
| `Throughput_vec_s` | 100 000 / `Total_s` | vetores/s |

**`diagnostico_serializacao_pgvector.csv`** — `Metrica`, `Bytes_total` e `Bytes_por_vetor` (tamanho do texto SQL preparado pelo `psycopg2` para os 100 000 vetores, em bytes), `Preparacao_cliente_s` (tempo de preparação desse texto no cliente, s).

---

## `cold_warm/` — Arranque a frio vs. *cache* quente (Secção 4.1.6)

| Ficheiro | Produzido por | Usado em |
|---|---|---|
| `resultados_cold_warm_<motor>_<Métrica>.csv` | `arranque_frio_<motor>.py` | Tabelas 4.21 e 4.22; Tabelas de síntese 4.36 e 4.37 |

Uma linha por réplica (10):

| Coluna | Significado | Unidade |
|---|---|---|
| `Arranque_s` | Do arranque do contentor até o motor e a coleção estarem disponíveis (verificado a cada 0,1 s) | s |
| `First_Resp_Cold_ms`, `First_Resp_Warm_ms` | Latência da primeira consulta da fase a frio e da fase quente | ms |
| `Cold_First10_Mean_ms` | Latência média das 10 primeiras consultas a frio | ms |
| `p50_Cold_ms`, `p95_Cold_ms`, `p50_Warm_ms`, `p95_Warm_ms` | Percentis da latência das 1 000 consultas de cada fase | ms |
| `Recall_Cold`, `Recall_Warm` | *Recall@10* de cada fase | % |
| `Excesso_Frio_s` | Tempo adicional da fase a frio face à fase quente: soma das 1 000 latências a frio menos a soma das 1 000 latências a quente (0 se for negativo) | s |

Nas Tabelas de síntese, o "arranque do contentor até à primeira resposta" é a mediana, entre as réplicas, de `Arranque_s` + `First_Resp_Cold_ms` / 1000.

---

## `disk/` — Consumo de disco (Secção 4.1.7)

| Ficheiro | Produzido por | Usado em |
|---|---|---|
| `disk_<motor>_<métrica>.csv` | `disco_<motor>.py` | Tabelas 4.23 e 4.24, Figuras 4.7 e 4.8; Tabelas de síntese 4.36 e 4.37 |
| `disk_chromadb_ficheiros_indice_<métrica>.csv` | `disco_chromadb.py` | Divisão do índice do ChromaDB nas Figuras 4.7 e 4.8 |
| `disk_*_rep<N>.csv` | O mesmo, três réplicas adicionais | Tabela 4.25 |
| `disk_qdrant_<métrica>_medicao1.csv`, `disk_qdrant_<métrica>_medicao2.csv` | `disco_qdrant.py` | Duas primeiras medições do Qdrant, antes da medição final; variação do total na Secção 4.1.7 (384,8 a 385,8 MiB em L2 e 463 a 471 MiB em Cosseno) |
| `replicas_disco.csv` | `analise_replicas.py` | Tabela 4.25 |

Todos os tamanhos em MiB.

| Motor | Colunas |
|---|---|
| Qdrant | `Segments_MB` (pastas de segmento), `Vetores_RocksDB_MB` (vetores, na base RocksDB comprimida), `Grafo_HNSW_MB` (grafo HNSW), `Restante_segmentos_MB`, `WAL_MB`, `Outros_MB`, `Total_MB`, `Total_sem_WAL_MB`, `Vetores_brutos_MB` (tamanho dos vetores em bruto, 488 MiB), `Rácio_compressão`, `Espera_indexacao_s` (tempo de espera até o índice estar completo, antes de medir, s) |
| ChromaDB | `Indice_HNSW_MB` (pastas do índice do hnswlib), `SQLite_MB`, `WAL_MB` (registo de escrita do SQLite), `Outros_MB`, `Total_MB`, `Total_sem_WAL_MB`, `Vetores_brutos_MB` |
| pgvector | `Tabela_MB`, `HNSW_MB`, `Chave_primaria_MB`, `TOAST_MB`, `Outros_MB`, `Total_MB` (obtido com `pg_total_relation_size`), `WAL_cluster_MB` (WAL de todo o *cluster*, não incluído no total) |

Os ficheiros `disk_qdrant_<métrica>_medicao1.csv` foram produzidos por uma versão anterior do `disco_qdrant.py` e não têm as colunas da decomposição (`Vetores_RocksDB_MB`, `Grafo_HNSW_MB`, `Restante_segmentos_MB` e `Rácio_compressão`).

O `disk_chromadb_ficheiros_indice_*.csv` indica o tamanho em bytes (`Bytes`) de cada ficheiro do hnswlib (`Ficheiro`): `data_level0.bin`, `link_lists.bin`, `length.bin`, `header.bin` e `index_metadata.pickle`.

**`replicas_disco.csv`** — uma linha por motor e métrica: `N` (réplicas) e a mediana, o mínimo e o máximo do total sem o WAL (`Total_*_MiB`) e do WAL (`WAL_*_MiB`; no pgvector, o WAL de todo o *cluster*).

---

## `concurrency/` — Concorrência (Secção 4.1.8)

| Ficheiro | Produzido por | Usado em |
|---|---|---|
| `resultados_concorrencia_<motor>_<métrica>.csv` | `escalabilidade_<motor>.py` (campanha principal, antes de as colunas do CPU serem acrescentadas) | Tabelas 4.27 e 4.28, Figuras 4.9 e 4.10; Tabelas de síntese 4.36 e 4.37 |
| `resultados_concorrencia_chromadb_http_<métrica>.csv` | `escalabilidade_chromadb_http.py` (campanha principal) | Tabela 4.29 |
| `diagnostico_concorrencia.csv` | `diagnostico_concorrencia.py` | Tabela 4.26 |
| `diagnostico_concorrencia_keepalive.csv` | `diagnostico_concorrencia.py --keepalive` | Texto da Secção 4.1.8 (qdrant-client com e sem keep-alive) |
| `resultados_concorrencia_<motor>_<métrica>_cpu.csv` | `escalabilidade_<motor>.py` (também `chromadb_http`) | Tabela 4.30 (uso de CPU); *throughput* a menos de 2% da campanha principal (Qdrant em Cosseno: 3,8%) |
| `resultados_concorrencia_<motor>_<métrica>_isolado.csv` | `escalabilidade_<motor>.py --niveis 8 16 32 --sufixo _isolado`, com o cliente nos núcleos 0 e 1 (`taskset`) e os contentores nos núcleos 2 e 3 | Tabela 4.31 |
| `resultados_concorrencia_qdrant_<métrica>_<sufixo>_segmentos.txt` | `escalabilidade_qdrant.py` | Número de segmentos da coleção do Qdrant antes e depois do ensaio (4 nos três ficheiros. O ensaio de CPU em Cosseno usou a mesma coleção `disk_test_cosine` que o ensaio com núcleos separados em Cossenol) |
| `resultados_concorrencia_qdrant_l2_cpu_3segmentos.csv` | `escalabilidade_qdrant.py` | Coleção do Qdrant recriada com 3 segmentos (590 e 1 737 QPS com 1 e 32 processos), Secção 4.1.8 |

**`resultados_concorrencia_*.csv`** — uma linha por réplica (3) e número de processos cliente (1, 2, 4, 8, 16, 24, 32; nos ficheiros `_isolado`, 8, 16 e 32): `Replica`, `Processos`, `QPS` (*throughput*, consultas/s), `p50_ms`, `p95_ms`, `p99_ms` (percentis da latência, ms), `Repeticoes` (consultas repetidas depois de um erro de ligação) e `Falhas` (consultas que falharam depois de 3 tentativas). Os ficheiros `_cpu` e `_isolado` acrescentam o uso de CPU durante as 10 000 consultas medidas de cada nível (`psutil`): `Cliente_nucleos` (tempo de CPU dos processos cliente a dividir pela duração do nível, em núcleos), `Cliente_pct_maquina` (o mesmo em percentagem dos 4 núcleos), `Host_CPU_media_pct` (uso de toda a máquina, %), `Host_nucleo_max_pct` (média, ao longo do nível, do núcleo mais carregado em cada leitura, %), `Servidor_nucleos_aprox` (máquina menos cliente, em núcleos; inclui o sistema operativo e o Docker) e `Amostras_CPU` (número de leituras, cerca de uma por segundo).

Na campanha principal, o número de segmentos da coleção do Qdrant não foi registado; uma coleção recriada com 3 segmentos atingiu cerca de mais 20% de *throughput* em L2 (Secção 4.1.8; `resultados_concorrencia_qdrant_l2_cpu_3segmentos.csv`). O número de segmentos dessa coleção foi verificado depois do ensaio e não tem ficheiro `_segmentos.txt`. Os resultados do Qdrant com CPU e com núcleos separados usam coleções com 4 segmentos, como a que reproduziu a campanha principal.

**`diagnostico_concorrencia.csv`** — uma linha por modo de geração da carga e número de clientes (L2, uma réplica, 5 000 consultas): `Motor`, `Cliente` (biblioteca cliente ou `http`), `Geracao_carga` (`threads` ou `processos`), `Clientes`, `QPS`, `p50_ms`, `p95_ms`, `Repeticoes`, `Falhas`, `Pct_repetidas`, `Pct_falhadas`.

**`diagnostico_concorrencia_keepalive.csv`** — as mesmas colunas, só com o Qdrant, em três modos corridos na mesma sessão: `qdrant-client` (configuração por omissão, que desliga o keep-alive para `localhost`), `qdrant-client-keepalive` (`limits=httpx.Limits(max_keepalive_connections=20)`) e `http`. Acrescenta `TIME_WAIT_fim`: ligações TCP ao porto 6333 em TIME-WAIT no fim de cada nível. A contagem inclui as ligações deixadas pelo modo anterior que ainda não expiraram (o TIME-WAIT dura 60 s no Linux), pelo que, no `qdrant-client-keepalive`, desce de nível para nível em vez de subir.

---

## `pgvector_sensitivity/` — Análise de sensibilidade: memória do PostgreSQL no pgvector (Secção 4.1.9)

O pgvector a um milhão de vetores com a memória dimensionada para os dados (`afinado`: `shared_buffers` de 2 GB e `maintenance_work_mem` de 2 GB, contentor `pgvector-tuned`), comparado com a configuração por omissão medida de novo no mesmo período (`controlo`) e com as duas células intermédias de um desenho 2x2 em L2 (`buffers`: `shared_buffers` de 2 GB e `maintenance_work_mem` de 1 GB; `mwm`: `shared_buffers` de 128 MB e `maintenance_work_mem` de 2 GB).

| Ficheiro | Produzido por | Usado em |
|---|---|---|
| `results_pgvector_<métrica>_afinado.csv`, `results_pgvector_<métrica>_controlo.csv` | `benchmark_base_pgvector.py --perfil afinado` / `--perfil controlo` (10 réplicas) | Tabela 4.32 |
| `results_pgvector_l2_buffers.csv`, `results_pgvector_l2_mwm.csv` | `benchmark_base_pgvector.py --perfil buffers` / `--perfil mwm` (3 réplicas) | Tabela 4.33 |
| `results_pgvector_l2_<perfil>_avisos.txt` | `benchmark_base_pgvector.py` | Texto do aviso do pgvector em cada réplica (Secção 4.1.9: com 1 GB, o grafo deixou de caber depois de cerca de 895 600 vetores) |
| `testes_pgvector_afinado.csv` | `analise_pgvector_afinado.py` | Texto da Secção 4.1.9 |
| `testes_pgvector_controlo.csv` | `analise_pgvector_afinado.py` | Texto da Secção 4.1.9 (controlo) |
| `testes_pgvector_2x2_l2.csv` | `analise_pgvector_2x2.py` | Tabela 4.33 e o seu texto |
| `resultados_otimizacao_pgvector_<Métrica>_afinado_rep<N>.csv` | `otimizacao_pgvector.py --perfil afinado --m 16 --ef-search ... --replica N` | Tabela 4.35 |
| `resumo_otimizacao_pgvector_afinado_<Métrica>.csv` | `analise_otimizacao_pgvector_afinado.py` | Tabela 4.35 |

O tempo no servidor com a memória dimensionada está em `latency/diagnostico_pgvector_servidor_<métrica>_afinado*.csv` (Tabela 4.34).

**`results_pgvector_*_<perfil>.csv`** — as mesmas colunas do `results_<motor>_<métrica>.csv` de `benchmark_base/`, só na escala de 1 000 000. Os ficheiros `buffers` e `mwm` acrescentam `MWM_sessao` (o `maintenance_work_mem` na sessão, confirmado com `SHOW` depois do `SET`) e `Aviso_grafo_fora_memoria` (1 se o pgvector avisou que o grafo HNSW deixou de caber no `maintenance_work_mem` durante o `CREATE INDEX`); os ficheiros `afinado` e `controlo` foram escritos antes de estas duas colunas serem acrescentadas. Na terceira réplica do `mwm`, o `RAM_Build_Peak_GB` (3,55) e o `RAM_Query_Avg_GB` (1,58) estão cerca de 1,4 GiB acima dos das outras duas (2,18 e 0,18), perto do tamanho da tabela e do índice, enquanto o tempo de construção do índice e a latência são iguais. Com 128 MB de `shared_buffers`, essa memória só pode ser *cache* de ficheiros do sistema operativo, contada no contentor nessa réplica (Secção 4.1.9); as tabelas da tese usam a mediana.

**`testes_pgvector_afinado.csv`** — uma linha por métrica, comparação (`Comparacao`: `pgvector_afinado` contra `pgvector_omissao`, `qdrant` ou `qdrant_http`, todos a um milhão de vetores e com 10 réplicas) e estatística (`Medida`: `p50_ms` ou `p95_ms`): `N_*`, `Mediana_*_ms`, `Min_*_ms`, `Max_*_ms`, `Diferenca_ms` e `Diferenca_pct` (afinado − outro), `U`, `p`, `Cliff_delta`, `Hodges_Lehmann_ms` e `p_Holm` (sobre os 12 testes).

**`testes_pgvector_controlo.csv`** — o `controlo` contra a campanha principal (`pgvector_omissao`) e o `afinado` contra o `controlo`, por métrica e estatística: `Mediana_a_ms`, `Mediana_b_ms`, `Diferenca_pct`, `U`, `p`, `Cliff_delta` e `p_Holm` (sobre estes 8 testes, uma família à parte).

**`testes_pgvector_2x2_l2.csv`** — uma linha por medida (`Index_Build_s`, `p50_ms`, `p95_ms`, `QPS`, `RAM_Build_Peak_GB`, `RAM_Query_Avg_GB`, `Recall@10`) e par de células que diferem num só parâmetro (`Efeito`): `Celula_a`, `Celula_b`, `N_a`, `N_b`, `Mediana_a`, `Mediana_b`, `Diferenca`, `Diferenca_pct` (a − b), `U`, `p`, `Cliff_delta` e `p_Holm` (correção de Holm sobre as 4 comparações de cada medida). Com 3 contra 10 réplicas, o menor p exato é 0,007 (0,028 depois da correção de Holm).

**`resultados_otimizacao_pgvector_<Métrica>_afinado_rep<N>.csv`** — as mesmas colunas dos ficheiros da otimização, com `m = 16` e os valores de `ef_search` testados (L2: 64, 80, 96, 112, 128; Cosseno: 64, 96, 104, 112).

**`resumo_otimizacao_pgvector_afinado_<Métrica>.csv`** — uma linha por motor (`pgvector_afinado` ou `qdrant`, as réplicas do Qdrant em `optimization/` com `m = 16` e `ef_search = 64`) e `ef_search`: `N` e a mediana, o mínimo e o máximo do `Recall_*` (%) e do `p50_*_ms`. Com 3 réplicas de cada lado, a comparação é descritiva (o menor p exato do teste de Mann-Whitney é 0,1).
