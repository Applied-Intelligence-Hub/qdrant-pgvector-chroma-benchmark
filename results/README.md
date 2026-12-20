# Results: data dictionary

**English** | [Português](README.pt.md)

Final CSV files of the thesis, one folder per experiment. Every value in Chapter 4 comes from these files.
File and column names are in Portuguese or English, as written by the scripts; this page explains each column and its unit.

Conventions: `<engine>` is `qdrant`, `chromadb` or `pgvector`; `<metric>` is `l2` or `cosine` (`L2` or `Cosine` in some file names).
Column names use MB and GB, as written by the scripts; they are binary units (2^20 and 2^30 bytes), which the thesis reports as MiB and GiB. Decimal separator: point.

---

## `benchmark_base/` — Base benchmark (Section 4.1.1)

| File | Produced by | Used in |
|---|---|---|
| `results_<engine>_<metric>.csv` | `benchmark_base_<engine>.py` | Source of the medians and tests below |
| `results_qdrant_<metric>_protocolo_lote.csv` | `benchmark_base_qdrant.py --protocolo lote` | Table 4.3 (same columns, 100,000 scale only) |
| `results_qdrant_<metric>_http.csv` | `benchmark_base_qdrant.py --cliente http` | Row "Qdrant (HTTP direto)" in Tables 4.1 and 4.2 (same columns, 1,000,000 scale only; insertion and indexing as in the base benchmark) |
| `results_qdrant_<metric>_1seg.csv` | `benchmark_base_qdrant.py --segmentos 1` | Table 4.4 (same columns, 1,000,000 scale only, plus the `Segments` column: number of segments of the collection after indexing) |
| `medianas_base_<metric>.csv` | `analise_estatistica.py` | Tables 4.1 and 4.2; synthesis Tables 4.36 and 4.37 |
| `testes_base.csv` | `analise_estatistica.py` | Tables 4.5 and 4.6 |
| `testes_protocolo_lote.csv` | `analise_protocolo_lote.py` | Table 4.3 |
| `testes_qdrant_http.csv` | `analise_qdrant_http.py` | Comparison of Qdrant through `qdrant-client` and through direct HTTP requests at 1M vectors (Sections 4.1.2 and 5.6) |
| `testes_qdrant_segmentos.csv` | `analise_qdrant_segmentos.py` | Table 4.4 (Qdrant with a single segment holding data against default Qdrant, pgvector and ChromaDB) |

**`results_<engine>_<metric>.csv`** — one row per replica (10) and scale (100 to 1,000,000 vectors):

| Column | Meaning | Unit |
|---|---|---|
| `Replicate` | Replica number | — |
| `Scale` | Number of vectors in the collection | vectors |
| `Ingest_Time_s` | Time to send the vectors | s |
| `Index_Build_s` | Time to build the HNSW index after the insertion (empty in ChromaDB, which updates the index during insertion) | s |
| `Ready_Time_s` | Time until the collection is searchable (insertion + index) | s |
| `RAM_Baseline_GB` | Container memory at idle, before the insertion | GiB |
| `RAM_Build_Peak_GB` | Peak memory during insertion and index build, above idle | GiB |
| `RAM_Query_Avg_GB` | Mean memory during the queries, above idle | GiB |
| `p50_ms`, `p95_ms`, `p99_ms` | Latency percentiles of the 10,000 queries | ms |
| `QPS` | Sequential throughput | queries/s |
| `Recall@10` | Fraction of the 10 true neighbours returned | 0–1 |

**`medianas_base_<metric>.csv`** — the same columns, with the median of the 10 replicas per engine (`Motor`) and scale.

**`testes_base.csv`** — one row per metric, scale, pair of engines and statistic:

| Column | Meaning |
|---|---|
| `Metrica`, `Scale` | Metric and scale |
| `Par` | Pair compared, as "A vs B" |
| `Estatistica` | Statistic compared over the 10 replicas (`p50_ms` or `p95_ms`) |
| `Mediana_A`, `Mediana_B` | Median of the 10 replicas of each engine (ms) |
| `U`, `p` | Exact Mann-Whitney U statistic and its two-sided p-value |
| `p_Holm` | p-value after Holm's correction over the 60 tests |
| `Cliff_delta` | Cliff's delta (effect size, −1 to 1; negative means A is faster) |
| `HL_ms` | Hodges-Lehmann estimate of the difference A − B (ms) |
| `Mais_rapido` | Engine with the lower median |

**`testes_protocolo_lote.csv`** — one row per metric, comparing the total time (`Ready_Time_s`) of Qdrant at 100,000 vectors with the two indexing protocols: `N_base` and `N_lote` (replicas), `Mediana_*_s`, `Min_*_s` and `Max_*_s` (median, minimum and maximum of each protocol, s), `Diferenca_s` and `Diferenca_pct` (lote − base), `U`, `p`, `Cliff_delta`, `Hodges_Lehmann_s` and `p_Holm` (Holm's correction over the 2 tests).

**`testes_qdrant_http.csv`** — one row per metric and statistic (`Medida`: `p50_ms` or `p95_ms`), comparing the 10 replicas with `qdrant-client` and with direct HTTP requests: `N_client`, `N_http`, `Mediana_*_ms`, `Min_*_ms`, `Max_*_ms`, `Diferenca_ms` and `Diferenca_pct` (http − client), `U`, `p`, `Cliff_delta`, `Hodges_Lehmann_ms` and `p_Holm` (over the 4 tests).

**`testes_qdrant_segmentos.csv`** — one row per metric, comparison and measure (`Ready_Time_s`, `p50_ms`, `p95_ms`, `QPS` and `Recall@10`), comparing the 10 replicas of Qdrant with a single segment holding data with those of default Qdrant, pgvector and ChromaDB: `N_1seg`, `N_outro`, `Mediana_1seg`, `Mediana_outro`, `U`, `p` (exact), `Cliff_delta`, `Hodges_Lehmann` (single segment − other, in the units of the measure) and `p_Holm` (over the 30 tests).

---

## `latency/` — Detailed latency and diagnostics (Section 4.1.2)

| File | Produced by | Used in |
|---|---|---|
| `latencias_<engine>_<metric>.csv` | `latencia_<engine>.py` | Figures 4.1 and 4.2 |
| `latencias_<engine>_<metric>_resumo.csv` | `latencia_<engine>.py` | Tables 4.7 and 4.8 |
| `latencias_qdrant_<metric>_keepalive.csv`, `latencias_qdrant_<metric>_keepalive_resumo.csv` | `latencia_qdrant.py --keepalive` | Row "Cliente qdrant-client com keep-alive" in Table 4.9: the client reuses connections (`limits=httpx.Limits(max_keepalive_connections=20)`) |
| `latencias_qdrant_<metric>_controlo.csv`, `latencias_qdrant_<metric>_controlo_resumo.csv` | `latencia_qdrant.py --sufixo _controlo` | Control of the keep-alive test: the default client measured again in the same session (Section 4.1.2) |
| `diagnostico_qdrant_<metric>.csv` | `diagnostico_qdrant.py` | Table 4.9 |
| `diagnostico_pgvector_<metric>.csv` | `diagnostico_pgvector.py` | Original diagnostic, replaced by the next one (kept for reference) |
| `diagnostico_pgvector_servidor_<metric>_<profile>.csv` | `diagnostico_pgvector_servidor.py` | Table 4.10 (`omissao`); Table 4.34 (`omissao` and `afinado`) |
| `diagnostico_pgvector_servidor_<metric>_<profile>_resumo.csv` | `diagnostico_pgvector_servidor.py` | Same tables: medians and container memory of each pass |
| `diagnostico_pedido_vazio_<engine>_<metric>.csv` | `diagnostico_pedido_vazio.py` | Table 4.11 |

| File | Columns |
|---|---|
| `latencias_*.csv` | `Replica` (1–5), `Query_ID` (1–10,000), `Latency_ms` (latency of each query, measured in the client) |
| `latencias_*_resumo.csv` | `Motor`, `Metrica`, `Replica`, percentiles `p10` to `p99_9` and `Max` (ms), `Skewness` and `Kurtosis` of the distribution of each replica |
| `diagnostico_qdrant_*.csv` | `Replica`, `Query_ID`, `Cliente_ms` (latency of a direct HTTP request, in the client), `Servidor_ms` (search time reported by Qdrant in the response) |
| `diagnostico_pgvector_<metric>.csv` | `Consulta` (query number), `Cliente_ms` (latency in the client), `Planeamento_ms` and `Execucao_ms` (planning and execution time in PostgreSQL, from `EXPLAIN ANALYZE`) |
| `diagnostico_pgvector_servidor_*.csv` (without `_resumo`) | One row per query (10,000) and three passes, each after a restart and the same warm-up: `Cliente_A_ms` (latency in the client, pass A, the reference); `Cliente_B_ms`, `Planeamento_ms`, `Execucao_ms`, `Blocos_hit` (blocks found in `shared_buffers`), `Blocos_lidos` (blocks requested from the operating system), `Leitura_IO_ms` (time of those reads, `track_io_timing`) and `Planeamento_blocos_lidos` (pass B, `EXPLAIN (ANALYZE, BUFFERS, TIMING OFF)`); `Cliente_C_ms` and `Servidor_log_ms` (pass C: latency in the client and total duration of the statement in the server, from `log_min_duration_statement`) |
| `diagnostico_pgvector_servidor_*_resumo.csv` | `Perfil`, `Metrica`, `shared_buffers`, `Tabela_MiB` and `Indices_MiB` (size of the table and of its indexes); medians of the columns above (`*_p50_ms`, `Blocos_*_p50`), `Servidor_EXPLAIN_p50_ms` (median of planning + execution), `Blocos_lidos_total`, `Consultas_com_leituras_pct` and `Leitura_IO_total_s`; container memory at the end of each pass (`Mem_A_*`, `Mem_B_*`, `Mem_C_*`, GiB): `usage`, `docker_stats` (usage − inactive_file) and the cgroup's `anon`, `file`, `active_file`, `inactive_file` and `shmem` |
| `diagnostico_pedido_vazio_*.csv` | `Replica` (1–3), `Consulta` (1–10,000), `Pesquisa_ms` (latency of a query, by direct HTTP requests in Qdrant and ChromaDB and by `psycopg2` in pgvector), `Vazio_ms` (latency of the empty request sent just before it: `GET /` in Qdrant, `/api/v2/heartbeat` in ChromaDB, `SELECT 1` in pgvector), `Servidor_ms` (server time of the query, when known: the `time` field of Qdrant's response and the statement duration logged by PostgreSQL; empty in ChromaDB) |

The server time of ChromaDB in Table 4.11 is the median of `Pesquisa_ms` minus the median of `Vazio_ms`. In Qdrant and pgvector, the same estimate exceeds the measured server time by 0.23 to 0.34 ms.

---

## `ram_profiling/` — RAM profiling (Section 4.1.3)

| File | Produced by | Used in |
|---|---|---|
| `ram_<engine>_<metric>.csv` | `monitorizar_ram.py` with `ram_inserir_<engine>.py` | Figure 4.3, Tables 4.12 and 4.13; synthesis Tables 4.36 and 4.37 |
| `ram_<engine>_<metric>_rep<N>.csv` | The same, three additional replicas | Table 4.14 |
| `ram_qdrant_l2_execucao_inicial.csv` | `monitorizar_ram.py` with `ram_inserir_qdrant.py` | First run of Qdrant in L2 (peak increase of 1.29 GiB), mentioned in Section 4.1.3 |
| `replicas_ram.csv` | `analise_replicas.py` | Table 4.14 |

Columns: `Tempo_Segundos` (time since the start of the recording, s) and `RAM_MB` (container memory as reported by `docker stats`, i.e. total memory minus inactive file cache, MB). The first row is the idle value; increases in the thesis are relative to it.

**`replicas_ram.csv`** — one row per engine and metric: `N` (replicas), the median, minimum and maximum of the peak increase (`Pico_acrescimo_*_MiB`), of the increase at the end of the recording (`Fim_acrescimo_*_MiB`) and of its duration (`Duracao_*_s`).

---

## `optimization/` — Parameter optimization (Section 4.1.4)

| File | Produced by | Used in |
|---|---|---|
| `resultados_otimizacao_<engine>_<Metric>.csv` | `otimizacao_<engine>.py` | Tables 4.15 and 4.16, Figure 4.4; recall-matched comparison, Table 4.18 |
| `resultados_otimizacao_<engine>_<Metric>_rep<N>.csv` | `otimizacao_<engine>.py --m ... --replica N` | Table 4.17 (selected values of `m`, three replicas) |
| `resultados_otimizacao_qdrant_L2_rep1_descartada.csv` | `otimizacao_qdrant.py --m 16 24 --replica 1` | Discarded replica, repeated (Section 4.1.4): with `m=24`, a median latency of about 25 ms and a Recall@10 above the other replicas |
| `replicas_otimizacao.csv` | `analise_replicas.py` | Table 4.17 |
| `leitura_8gib/` | see below | Section 4.1.4, the reading of about 8 GiB of Qdrant in an earlier run |

| Column | Meaning | Unit |
|---|---|---|
| `DB`, `Metric` | Engine and metric | — |
| `m`, `ef_search` | HNSW parameters tested (`ef_construction` = 200) | — |
| `Recall_10` | Recall@10 over 1,000 queries | % |
| `p50_ms` | Median latency over the same queries | ms |
| `Total_GB` | Total container memory | GiB |
| `Anon_GB` | Anonymous memory (allocated by the process) | GiB |
| `File_GB` | File cache charged to the container | GiB |
| `Shmem_GB` | Shared memory (PostgreSQL `shared_buffers`) | GiB |

The "own memory" in the thesis tables is `Anon_GB` (plus `Shmem_GB` for pgvector).

**`replicas_otimizacao.csv`** — one row per engine, metric, `m` and `ef_search`: `N` (replicas) and the median, minimum and maximum of `Recall_10` (`Recall_*`, %) and of `p50_ms` (`p50_*_ms`). `analise_replicas.py` reads only the files ending in `_rep<N>.csv`, so the discarded replica is left out.

**`leitura_8gib/`** — Qdrant's optimization measured with the ways of reading the container's memory of earlier versions of the script, used in Section 4.1.4 to explain a reading of about 8 GiB. Same columns as above for `DB` to `p50_ms`; `RAM_GB` is the memory reading of each version, in GiB:

| File | Produced by | Content |
|---|---|---|
| `resultados_otimizacao_qdrant_<Metric>_execucao_anterior.csv` | earlier version of `otimizacao_qdrant.py` | Log of the earlier run: `RAM_GB` between 7.989 and 7.999 GiB in the 18 configurations, 99.9% of the container's 8 GiB limit |
| `resultados_otimizacao_qdrant_<Metric>_memoria_apos_reinicio.csv` | `otimizacao_qdrant_memoria_apos_reinicio.py` | `RAM_GB`: total memory of the container (cgroup `usage`) after a restart, with two other 1M-vector collections in the instance; `Anon_GB`, `File_GB`, `Shmem_GB` split it. The Cosine file also has the same reading before the restart (`RAM_antes_reinicio_GB`, `Anon_antes_GB`, `File_antes_GB`); the L2 file was written before these columns were added |
| `resultados_otimizacao_qdrant_<Metric>_memoria_sem_reinicio.csv` | `otimizacao_qdrant_memoria_sem_reinicio.py` | `RAM_GB`: total memory right after indexing, without a restart and with the collection in memory; `Anon_GB`, `File_GB`, `Active_file_GB` and `Inactive_file_GB` split it |

---

## `batch_insertion/` — Batch insertion (Section 4.1.5)

| File | Produced by | Used in |
|---|---|---|
| `resultados_batch_<engine>_<Metric>.csv` | `lote_inserir_<engine>.py` | Tables 4.19 and 4.20, Figures 4.5 and 4.6; synthesis Tables 4.36 and 4.37 |
| `diagnostico_serializacao_pgvector.csv` | `diagnostico_serializacao_pgvector.py` | Text of Section 4.1.5 |

**`resultados_batch_*.csv`** — one row per batch size and replica (3):

| Column | Meaning | Unit |
|---|---|---|
| `Batch_Size` | Batch size requested | vectors |
| `Pedido_efetivo` | Size of each request actually sent (capped by Qdrant and ChromaDB) | vectors |
| `Replica` | Replica number | — |
| `Ingestao_s` | Time to send the 100,000 vectors | s |
| `Indexacao_s` | Time to build the index (Qdrant and pgvector) | s |
| `Primeira_consulta_s` | Time of a first query after the insertion (ChromaDB, to make sure the collection is searchable) | s |
| `Total_s` | Time until the collection is searchable | s |
| `Throughput_vec_s` | 100,000 / `Total_s` | vectors/s |

**`diagnostico_serializacao_pgvector.csv`** — `Metrica`, `Bytes_total` and `Bytes_por_vetor` (size of the SQL text prepared by `psycopg2` for the 100,000 vectors, bytes), `Preparacao_cliente_s` (time to prepare it in the client, s).

---

## `cold_warm/` — Cold start vs. warm cache (Section 4.1.6)

| File | Produced by | Used in |
|---|---|---|
| `resultados_cold_warm_<engine>_<Metric>.csv` | `arranque_frio_<engine>.py` | Tables 4.21 and 4.22; synthesis Tables 4.36 and 4.37 |

One row per replica (10):

| Column | Meaning | Unit |
|---|---|---|
| `Arranque_s` | From container start until the engine and the collection are available (checked every 0.1 s) | s |
| `First_Resp_Cold_ms`, `First_Resp_Warm_ms` | Latency of the first query of the cold and warm phases | ms |
| `Cold_First10_Mean_ms` | Mean latency of the first 10 cold queries | ms |
| `p50_Cold_ms`, `p95_Cold_ms`, `p50_Warm_ms`, `p95_Warm_ms` | Latency percentiles of the 1,000 queries of each phase | ms |
| `Recall_Cold`, `Recall_Warm` | Recall@10 of each phase | % |
| `Excesso_Frio_s` | Extra time of the cold phase over the warm phase: sum of the 1,000 cold latencies minus the sum of the 1,000 warm ones (0 if negative) | s |

The synthesis tables report "container start to first answer" as the median, over the replicas, of `Arranque_s` + `First_Resp_Cold_ms` / 1000.

---

## `disk/` — Disk usage (Section 4.1.7)

| File | Produced by | Used in |
|---|---|---|
| `disk_<engine>_<metric>.csv` | `disco_<engine>.py` | Tables 4.23 and 4.24, Figures 4.7 and 4.8; synthesis Tables 4.36 and 4.37 |
| `disk_chromadb_ficheiros_indice_<metric>.csv` | `disco_chromadb.py` | Split of the ChromaDB index in Figures 4.7 and 4.8 |
| `disk_*_rep<N>.csv` | The same, three additional replicas | Table 4.25 |
| `disk_qdrant_<metric>_medicao1.csv`, `disk_qdrant_<metric>_medicao2.csv` | `disco_qdrant.py` | First two measurements of Qdrant, before the final one; variation of the total in Section 4.1.7 (384.8 to 385.8 MiB in L2 and 463 to 471 MiB in Cosine) |
| `replicas_disco.csv` | `analise_replicas.py` | Table 4.25 |

All sizes in MiB.

| Engine | Columns |
|---|---|
| Qdrant | `Segments_MB` (segment folders), `Vetores_RocksDB_MB` (vectors, in the compressed RocksDB store), `Grafo_HNSW_MB` (HNSW graph), `Restante_segmentos_MB`, `WAL_MB`, `Outros_MB`, `Total_MB`, `Total_sem_WAL_MB`, `Vetores_brutos_MB` (raw size of the vectors, 488 MiB), `Rácio_compressão`, `Espera_indexacao_s` (time waited until the index was complete, before measuring, s) |
| ChromaDB | `Indice_HNSW_MB` (hnswlib index folders), `SQLite_MB`, `WAL_MB` (SQLite write-ahead log), `Outros_MB`, `Total_MB`, `Total_sem_WAL_MB`, `Vetores_brutos_MB` |
| pgvector | `Tabela_MB`, `HNSW_MB`, `Chave_primaria_MB`, `TOAST_MB`, `Outros_MB`, `Total_MB` (from `pg_total_relation_size`), `WAL_cluster_MB` (WAL of the whole cluster, not included in the total) |

The `disk_qdrant_<metric>_medicao1.csv` files were produced by an earlier version of `disco_qdrant.py` and lack the breakdown columns (`Vetores_RocksDB_MB`, `Grafo_HNSW_MB`, `Restante_segmentos_MB` and `Rácio_compressão`).

`disk_chromadb_ficheiros_indice_*.csv` lists the size in bytes (`Bytes`) of each hnswlib file (`Ficheiro`): `data_level0.bin`, `link_lists.bin`, `length.bin`, `header.bin` and `index_metadata.pickle`.

**`replicas_disco.csv`** — one row per engine and metric: `N` (replicas) and the median, minimum and maximum of the total without the WAL (`Total_*_MiB`) and of the WAL (`WAL_*_MiB`; in pgvector, the WAL of the whole cluster).

---

## `concurrency/` — Concurrency (Section 4.1.8)

| File | Produced by | Used in |
|---|---|---|
| `resultados_concorrencia_<engine>_<metric>.csv` | `escalabilidade_<engine>.py` (main campaign, before the CPU columns were added) | Tables 4.27 and 4.28, Figures 4.9 and 4.10; synthesis Tables 4.36 and 4.37 |
| `resultados_concorrencia_chromadb_http_<metric>.csv` | `escalabilidade_chromadb_http.py` (main campaign) | Table 4.29 |
| `diagnostico_concorrencia.csv` | `diagnostico_concorrencia.py` | Table 4.26 |
| `diagnostico_concorrencia_keepalive.csv` | `diagnostico_concorrencia.py --keepalive` | Text of Section 4.1.8 (qdrant-client with and without keep-alive) |
| `resultados_concorrencia_<engine>_<metric>_cpu.csv` | `escalabilidade_<engine>.py` (also `chromadb_http`) | Table 4.30 (CPU usage); throughput within 2% of the main campaign (Qdrant in Cosine: 3.8%) |
| `resultados_concorrencia_<engine>_<metric>_isolado.csv` | `escalabilidade_<engine>.py --niveis 8 16 32 --sufixo _isolado`, with the client on cores 0 and 1 (`taskset`) and the containers on cores 2 and 3 | Table 4.31 |
| `resultados_concorrencia_qdrant_<metric>_<suffix>_segmentos.txt` | `escalabilidade_qdrant.py` | Number of segments of the Qdrant collection before and after the run (4 in all three files. The Cosine CPU run used the same `disk_test_cosine` collection as the Cosine isolated-cores run) |
| `resultados_concorrencia_qdrant_l2_cpu_3segmentos.csv` | `escalabilidade_qdrant.py` | Qdrant collection recreated with 3 segments (590 and 1,737 QPS with 1 and 32 processes), Section 4.1.8 |

**`resultados_concorrencia_*.csv`** — one row per replica (3) and number of client processes (1, 2, 4, 8, 16, 24, 32; in the `_isolado` files, 8, 16 and 32): `Replica`, `Processos`, `QPS` (throughput, queries/s), `p50_ms`, `p95_ms`, `p99_ms` (latency percentiles, ms), `Repeticoes` (queries repeated after a connection error) and `Falhas` (queries that failed after 3 attempts). The `_cpu` and `_isolado` files add the CPU usage during the 10,000 measured queries of each level (`psutil`): `Cliente_nucleos` (CPU time of the client processes divided by the duration of the level, in cores), `Cliente_pct_maquina` (the same as a percentage of the 4 cores), `Host_CPU_media_pct` (use of the whole machine, %), `Host_nucleo_max_pct` (mean, over the level, of the busiest core in each reading, %), `Servidor_nucleos_aprox` (machine minus client, in cores; includes the operating system and Docker) and `Amostras_CPU` (number of readings, about one per second).

At the time of the main campaign, the Qdrant collection had an unrecorded number of segments; a recreated collection with 3 segments reached about 20% more throughput in L2 (Section 4.1.8; `resultados_concorrencia_qdrant_l2_cpu_3segmentos.csv`). The number of segments of that collection was checked after the run and has no `_segmentos.txt` file. The CPU and separate-core results of Qdrant use collections with 4 segments, like the one that reproduced the main campaign.

**`diagnostico_concorrencia.csv`** — one row per load mode and number of clients (L2, one replica, 5,000 queries): `Motor`, `Cliente` (client library or `http`), `Geracao_carga` (`threads` or `processos`), `Clientes`, `QPS`, `p50_ms`, `p95_ms`, `Repeticoes`, `Falhas`, `Pct_repetidas`, `Pct_falhadas`.

**`diagnostico_concorrencia_keepalive.csv`** — the same columns, Qdrant only, with three modes run in the same session: `qdrant-client` (default configuration, which disables keep-alive for `localhost`), `qdrant-client-keepalive` (`limits=httpx.Limits(max_keepalive_connections=20)`) and `http`. Adds `TIME_WAIT_fim`: TCP connections to port 6333 in TIME-WAIT at the end of each level. The count includes connections left by the previous mode that have not yet expired (TIME-WAIT lasts 60 s on Linux), so in `qdrant-client-keepalive` it falls from level to level instead of rising.

---

## `pgvector_sensitivity/` — Sensitivity analysis: PostgreSQL memory in pgvector (Section 4.1.9)

pgvector at 1M vectors with the memory sized for the data (`afinado`: `shared_buffers` 2 GB, `maintenance_work_mem` 2 GB, container `pgvector-tuned`), compared with the default configuration measured again in the same period (`controlo`) and with the two intermediate cells of a 2x2 design in L2 (`buffers`: `shared_buffers` 2 GB, `maintenance_work_mem` 1 GB; `mwm`: `shared_buffers` 128 MB, `maintenance_work_mem` 2 GB).

| File | Produced by | Used in |
|---|---|---|
| `results_pgvector_<metric>_afinado.csv`, `results_pgvector_<metric>_controlo.csv` | `benchmark_base_pgvector.py --perfil afinado` / `--perfil controlo` (10 replicas) | Table 4.32 |
| `results_pgvector_l2_buffers.csv`, `results_pgvector_l2_mwm.csv` | `benchmark_base_pgvector.py --perfil buffers` / `--perfil mwm` (3 replicas) | Table 4.33 |
| `results_pgvector_l2_<profile>_avisos.txt` | `benchmark_base_pgvector.py` | Text of pgvector's notice per replica (Section 4.1.9: with 1 GB, the graph stopped fitting after about 895,600 vectors) |
| `testes_pgvector_afinado.csv` | `analise_pgvector_afinado.py` | Text of Section 4.1.9 |
| `testes_pgvector_controlo.csv` | `analise_pgvector_afinado.py` | Text of Section 4.1.9 (control) |
| `testes_pgvector_2x2_l2.csv` | `analise_pgvector_2x2.py` | Table 4.33 and its text |
| `resultados_otimizacao_pgvector_<Metric>_afinado_rep<N>.csv` | `otimizacao_pgvector.py --perfil afinado --m 16 --ef-search ... --replica N` | Table 4.35 |
| `resumo_otimizacao_pgvector_afinado_<Metric>.csv` | `analise_otimizacao_pgvector_afinado.py` | Table 4.35 |

The server time of the tuned configuration is in `latency/diagnostico_pgvector_servidor_<metric>_afinado*.csv` (Table 4.34).

**`results_pgvector_*_<profile>.csv`** — the same columns as `results_<engine>_<metric>.csv` in `benchmark_base/`, 1,000,000 scale only. The `buffers` and `mwm` files add `MWM_sessao` (`maintenance_work_mem` in the session, checked with `SHOW` after the `SET`) and `Aviso_grafo_fora_memoria` (1 if pgvector reported that the HNSW graph no longer fits in `maintenance_work_mem` during `CREATE INDEX`); the `afinado` and `controlo` files were written before these two columns were added. In the third replica of `mwm`, `RAM_Build_Peak_GB` (3.55) and `RAM_Query_Avg_GB` (1.58) are about 1.4 GiB above the other two (2.18 and 0.18), close to the size of the table and the index, while the index build time and the latency are the same. With 128 MB of `shared_buffers`, this memory can only be the operating system's page cache, counted in the container in that replica (Section 4.1.9); the tables of the thesis use the median.

**`testes_pgvector_afinado.csv`** — one row per metric, comparison (`Comparacao`: `pgvector_afinado` vs. `pgvector_omissao`, `qdrant` or `qdrant_http`, all at 1M vectors with 10 replicas) and statistic (`Medida`: `p50_ms` or `p95_ms`): `N_*`, `Mediana_*_ms`, `Min_*_ms`, `Max_*_ms`, `Diferenca_ms` and `Diferenca_pct` (afinado − other), `U`, `p`, `Cliff_delta`, `Hodges_Lehmann_ms` and `p_Holm` (over the 12 tests).

**`testes_pgvector_controlo.csv`** — `controlo` vs. the main campaign (`pgvector_omissao`) and `afinado` vs. `controlo`, per metric and statistic: `Mediana_a_ms`, `Mediana_b_ms`, `Diferenca_pct`, `U`, `p`, `Cliff_delta` and `p_Holm` (over these 8 tests, a separate family).

**`testes_pgvector_2x2_l2.csv`** — one row per measure (`Index_Build_s`, `p50_ms`, `p95_ms`, `QPS`, `RAM_Build_Peak_GB`, `RAM_Query_Avg_GB`, `Recall@10`) and pair of cells that differ in one parameter (`Efeito`): `Celula_a`, `Celula_b`, `N_a`, `N_b`, `Mediana_a`, `Mediana_b`, `Diferenca`, `Diferenca_pct` (a − b), `U`, `p`, `Cliff_delta` and `p_Holm` (Holm's correction over the 4 comparisons of each measure). With 3 against 10 replicas, the smallest exact p is 0.007 (0.028 after Holm).

**`resultados_otimizacao_pgvector_<Metric>_afinado_rep<N>.csv`** — the same columns as the optimization files, for `m = 16` and the `ef_search` values tested (L2: 64, 80, 96, 112, 128; Cosine: 64, 96, 104, 112).

**`resumo_otimizacao_pgvector_afinado_<Metric>.csv`** — one row per engine (`pgvector_afinado` or `qdrant`, the Qdrant replicas of `optimization/` with `m = 16` and `ef_search = 64`) and `ef_search`: `N` and the median, minimum and maximum of `Recall_*` (%) and of `p50_*_ms`. With 3 replicas on each side, the comparison is descriptive (the smallest exact p of the Mann-Whitney test is 0.1).
