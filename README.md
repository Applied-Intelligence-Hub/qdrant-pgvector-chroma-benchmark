# Qdrant vs pgvector vs ChromaDB Benchmark

**English** | [Português](README.pt.md)

![Experimental Architecture](docs/architecture_diagram.png)

## Overview
This repository contains the experimental benchmarking code and data from the Master's thesis **"Análise Comparativa de SGBDV: Benchmark Experimental entre Qdrant, pgvector e ChromaDB"** (Francisco Caneira, Universidade Politécnica de Santarém, 2026). 

It evaluates the performance, resource efficiency (RAM/Disk), and operational trade-offs of three distinct Vector Database paradigms:
1. **Native Vector Engine:** Qdrant 1.9.4 (`qdrant-client` 1.9.2)
2. **Relational Extension:** pgvector 0.8.1 on PostgreSQL 16
3. **Hybrid Wrapper Architecture:** ChromaDB 1.5.5, a Rust server that combines the hnswlib index (C++) with SQLite for metadata (`chromadb` client 1.5.5)

All tests are conducted using the **SIFT1M dataset** (1 million vectors, 128 dimensions) and the **HNSW algorithm** with the same parameters in the three engines (`m=16`, `ef_construction=200`, `ef_search=64`), evaluated across both **L2 Distance** and **Cosine Similarity**.

Every number in the thesis comes from a CSV file in `results/`, produced by a script in `scripts/`. Script names, comments and terminal messages are in Portuguese, the language of the thesis.

## Key Findings
Results at the 1M-vector scale, for each metric (Tables 4.36 and 4.37 of the thesis). The best value of each row is in bold.

**L2 metric**

| | Qdrant | ChromaDB | pgvector |
|---|---:|---:|---:|
| Time until the collection is searchable (s) | **317.7** | 460.2 | 1,099.2 |
| Latency p50 (ms) | **2.02** | 2.45 | 4.34 |
| Latency p95 (ms) | **2.25** | 2.94 | 5.14 |
| Recall@10 (%) | **98.83** ² | 96.35 | 97.72 |
| Sequential throughput (QPS) | **493** | 398 | 241 |
| Maximum throughput under concurrency (QPS) | **1,448** | 676 | 533 |
| Batch insertion, 100,000 vectors (vec/s) | **5,797** | 4,435 | 3,029 |
| RAM: peak increase during indexing (MiB) | 1,553 | **1,052** | 1,224 |
| RAM: increase at the end of indexing (MiB) | 1,267 | 1,052 | **197** ¹ |
| Disk usage without WAL (MiB) | **384.9** | 795.5 | 1,361.6 |
| Cold start: container start to first answer (s) | 5.16 | 4.70 | **0.86** |
| Cold start: extra time over the 1,000 queries (s) | **0.02** | 5.08 | 10.88 |

**Cosine similarity**

| | Qdrant | ChromaDB | pgvector |
|---|---:|---:|---:|
| Time until the collection is searchable (s) | **297.5** | 456.4 | 1,168.1 |
| Latency p50 (ms) | **1.97** | 2.53 | 4.44 |
| Latency p95 (ms) | **2.21** | 2.96 | 5.26 |
| Recall@10 (%) | **98.82** ² | 96.36 | 97.72 |
| Sequential throughput (QPS) | **506** | 385 | 236 |
| Maximum throughput under concurrency (QPS) | **1,516** | 677 | 529 |
| Batch insertion, 100,000 vectors (vec/s) | **5,902** | 4,466 | 2,552 |
| RAM: peak increase during indexing (MiB) | 1,396 | **1,041** | 1,225 |
| RAM: increase at the end of indexing (MiB) | 1,236 | 1,041 | **197** ¹ |
| Disk usage without WAL (MiB) | **463.3** | 795.5 | 1,361.8 |
| Cold start: container start to first answer (s) | 5.82 | 4.70 | **0.88** |
| Cold start: extra time over the 1,000 queries (s) | **0.02** | 5.12 | 10.85 |

Medians of 10 replicas for the base benchmark (time until searchable, latency, recall and sequential throughput) and the cold start, and of 3 replicas for batch insertion and concurrency; one representative run for RAM profiling and disk usage (disk usage of Qdrant: three runs, the last one reported), whose ranking of the engines three additional replicas confirm (Tables 4.14 and 4.25 of the thesis). The latency rows come from the base benchmark; the detailed latency experiment (5 replicas, Section 4.1.2) is not summarised here, because its higher p95 for Qdrant reflects the default configuration of the `qdrant-client` library, which opens a new TCP connection for each query to a local server (Section 4.1.2). MB and GB are binary units (2^20 and 2^30 bytes), as in the thesis. The choice of metric does not change the ranking of the engines in any row.

¹ pgvector serves queries from the operating system's page cache, which this measurement counts only in part: the value is the memory the process keeps, not the memory it needs to serve queries.

² With Qdrant's default configuration, the collection has several segments, each with its own HNSW graph, and every query searches all of them. With a single segment holding data, like the single graph of pgvector and ChromaDB, Qdrant's Recall@10 drops to 96.99% in L2 and 96.98% in Cosine, below pgvector, and its p50 latency to 1.87 ms and 1.79 ms (Table 4.4).

* **Qdrant:** Offers the fastest indexing time, the lowest latency, the highest throughput (about 500 QPS sequentially and 1,450 QPS under concurrency) and the lowest disk usage. The cost is memory: the highest peak during indexing, which stays at about 1.2 GiB afterwards. It is also the slowest engine to become available after a restart, because it loads the whole index at startup. Under concurrency, the benchmark client takes 1.6 to 1.9 of the host's 4 cores, so Qdrant's plateau underestimates the capacity of its server (Section 4.1.8). Its higher Recall@10 comes from the several graphs it searches in its default configuration (note ²).
* **pgvector:** The fastest engine up to 100,000 vectors, but at 1M vectors it has the highest latency and the longest indexing time. It keeps the least memory after indexing (about 0.2 GiB) and answers first after a restart. This memory figure counts only part of the operating system's page cache, from which pgvector serves its queries (about 1.3 GiB for the table and the index). These results use PostgreSQL's default configuration (`shared_buffers` of 128 MB), with the `maintenance_work_mem` of 1 GB set by the scripts for the index build. In a sensitivity analysis of the base benchmark at 1M vectors (Section 4.1.9), with the memory sized for the data (`shared_buffers` and `maintenance_work_mem` of 2 GB), its p50 fell from about 4.4 ms to about 1.5 ms (1.50 ms in L2 and 1.58 ms in Cosine), below Qdrant's with the same `ef_search` but with a lower Recall@10, and its index build time fell to about half, an effect of `maintenance_work_mem` (Table 4.33); at the same Recall@10, the two engines are close. The cost is about 2 GB of memory reserved for `shared_buffers`.
* **ChromaDB:** Ranks between the other two engines on most dimensions, with the lowest memory peak during indexing but the lowest Recall@10. Its first query after a restart takes about 4 s, while it loads the index. Queried through direct HTTP requests, it reaches the same throughput plateau as through its client library, so the plateau comes from the server.

See Chapter 4 and the decision matrix in Chapter 5 of the thesis for the full analysis and [Limitations and Notes](#limitations-and-notes) below for the conditions under which these results are valid.

## Prerequisites
To reproduce these experiments in isolated environments (as designed in the thesis), you will need:
* **OS:** Linux (Ubuntu Server 24.04 LTS recommended)
* **Docker Engine:** `docker-ce 29.3.0` or equivalent (with `cgroups v2` support for resource limiting)
* **Python:** Version 3.12
* **Hardware:** The thesis used an Intel Core i5-7400 (4 physical CPU cores) with 16 GiB of RAM. Each container is limited to a quota of 4 CPUs (`cpus: 4`) and 8 GiB of RAM without swap (`mem_limit` and `memswap_limit`). The benchmark client runs on the same host and shares its cores
* **CPU governor:** All final experiments used the `performance` governor (this setting is lost on reboot):
  ```bash
  echo performance | sudo tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor
  ```
* **Passwordless `sudo` for clearing the page cache**, used by the RAM profiling and cold start experiments (the cold start scripts stop if they cannot clear it). Open the sudoers file with `sudo visudo` and add, replacing `<user>` with your user name:
  ```
  <user> ALL=(ALL) NOPASSWD: /bin/sh -c echo 3 > /proc/sys/vm/drop_caches
  ```

## Setup and Installation

### 1. Install Docker
```bash
sudo apt update
sudo apt install ca-certificates curl gnupg -y

sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | \
  sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg

echo \
  "deb [arch=$(dpkg --print-architecture) \
  signed-by=/etc/apt/keyrings/docker.gpg] \
  https://download.docker.com/linux/ubuntu \
  $(lsb_release -cs) stable" | \
  sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt update
sudo apt install docker-ce docker-ce-cli containerd.io \
  docker-buildx-plugin docker-compose-plugin -y

sudo usermod -aG docker $USER
newgrp docker
```
### 2. Start the Docker Containers
The repository includes the configuration of each database, as listed in Appendix A of the thesis. Each engine runs in its own container, limited to a quota of 4 CPUs and 8 GiB of RAM. Setting `memswap_limit` equal to `mem_limit` prevents the containers from using swap, so a container that exceeds its memory limit fails instead of paging to disk. The CPU quota does not reserve cores. The containers share the host's 4 cores with the operating system and the benchmark client.

```bash
# Start Qdrant
docker compose -f docker/qdrant-compose.yml up -d

# Start pgvector
docker compose -f docker/pgvector-compose.yml up -d

# Start ChromaDB
docker compose -f docker/chromadb-compose.yml up -d
```

The sensitivity analysis of pgvector (Step 6) uses a fourth container, `pgvector-tuned` (Appendix A.2 of the thesis). It has the same image and limits as `pgvector`, listens on port 5433 so that both can coexist, has its own volume (`docker_pgvector_tuned_data`) and sets `shared_buffers` to 2 GB, `effective_cache_size` to 6 GB and `maintenance_work_mem` to 2 GB. Start it for that step and stop it during the other experiments:

```bash
docker compose -f docker/pgvector-tuned-compose.yml up -d
docker stop pgvector-tuned
```

Docker Compose names each volume `<folder>_<volume>`, after the folder that contains the compose files, so these commands create the volumes `docker_qdrant_data`, `docker_pgvector_data` and `docker_chromadb_data`. These are the names used by `monitorizar_ram.py` and by the commands below. If you move the compose files to another folder, check the names with `docker volume ls`.

Check that the services are running and that the limits are applied:

```bash
docker ps
docker inspect qdrant | grep -i memory
docker inspect pgvector | grep -i memory
docker inspect chromadb | grep -i memory
```

### 3. Install Python Dependencies

```bash
sudo apt install python3-venv python3-full -y
python3 -m venv vdb-env
source vdb-env/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```
This installs the official clients and the other libraries used by the scripts (`qdrant-client`, `psycopg2`, `pgvector`, `chromadb`, `requests`, `httpx`, `numpy`, `scipy`, `docker`, `psutil`, `tqdm`).

### 4. Download and Prepare the SIFT1M Dataset
Download the dataset from the [INRIA TEXMEX corpus](http://corpus-texmex.irisa.fr/) and prepare it with four scripts, run in this order:

```bash
wget ftp://ftp.irisa.fr/local/texmex/corpus/sift.tar.gz
tar -xvzf sift.tar.gz                       # creates sift/ with the .fvecs and .ivecs files

python3 scripts/converter_sift.py             # .fvecs/.ivecs -> sift/sift_base.npy, sift_query.npy, sift_gt.npy
python3 scripts/gerar_subconjuntos.py         # the first N vectors -> sift/subsets/sift_base_<N>.npy
python3 scripts/gerar_ground_truth_l2.py      # exact neighbours (L2) -> sift/gt/gt_<N>.npy
python3 scripts/gerar_ground_truth_cosseno.py # exact neighbours (Cosine) -> sift/gt_cosine/gt_<N>.npy
```

Or run everything at once (download, extraction, the four scripts and a final check of the files):

```bash
python3 scripts/preparar_dados.py
```

This creates the structure that every experiment script expects, relative to the repository root:

```
sift/sift_query.npy                  10,000 query vectors
sift/subsets/sift_base_<N>.npy       the first N base vectors, N = 100, 1000, 10000, 100000, 1000000
sift/gt/gt_<N>.npy                   the 10 nearest neighbours (L2) of each query in each subset
sift/gt_cosine/gt_<N>.npy            the same for the Cosine similarity
```

The subsets are deterministic (the first N vectors). SIFT1M only provides the ground truth of the full dataset in L2, so `gerar_ground_truth_l2.py` (L2) and `gerar_ground_truth_cosseno.py` (Cosine) compute the ground truth of every subset by exact search. See [`docs/DATASET.md`](docs/DATASET.md) for the details. The `sift/` folder is not versioned.

## How to Run the Benchmarks

The benchmark suite is entirely orchestrated using Python. Run the scripts sequentially from the **repository root**. Every experiment script takes `--metric l2` or `--metric cosine`, and writes its CSV files to the current folder; the final versions of those files are stored in `results/`.

There is no central orchestrator: each script is run individually, for each engine and metric, in the order below. Before each experiment, make sure the engines contain only what the experiment expects.

**ChromaDB volume cleanup (fixed step).** The ChromaDB server does not delete the index files of dropped collections, so the ChromaDB scripts that create collections (`benchmark_base_chromadb.py`, `otimizacao_chromadb.py`, `lote_inserir_chromadb.py` and `disco_chromadb.py`) empty the volume when they start, through `scripts/volume_chromadb.py`, and `monitorizar_ram.py` always empties it when the container is `chromadb`. The cleanup deletes **all** collections in the instance, including `disk_test_<metric>`. The latency, cold start and concurrency experiments, and the empty-request diagnostic of Step 5, read the `disk_test_<metric>` collection, so they must run right after the script that creates it (Step 1 or `disco_chromadb.py`), with none of the scripts above in between. The option `--keep-volume` (in the first three) skips the cleanup. To empty the volume by hand:

```bash
python3 scripts/volume_chromadb.py
```

### Step 1: Data Ingestion and RAM Profiling
Ingest the 1 million vectors into each engine while `scripts/monitorizar_ram.py` records the container's memory. The monitor restarts the container, waits for the service, runs the insertion script given in `--cmd` and samples `docker stats` (about every 3 s) until it ends. The option `--clean` empties the container's volume first, so that the recording starts from a clean state (for ChromaDB, the volume is always emptied).

```bash
sync; sudo sh -c 'echo 3 > /proc/sys/vm/drop_caches'
python3 scripts/monitorizar_ram.py --container qdrant --output ram_qdrant_l2.csv --clean \
        --cmd "python3 scripts/ram_inserir_qdrant.py --metric l2"
```

Repeat for `pgvector` and `chromadb`, and for `--metric cosine`. The insertion scripts also create the `disk_test_<metric>` collections used by Steps 4 and 5.

The thesis reports one representative run of each combination (Tables 4.12 and 4.13) and three additional replicas (Table 4.14), recorded with `--output ram_<engine>_<metric>_rep<N>.csv`.

### Step 2: Base Performance Benchmarking
These scripts execute 10 replicas at five scales (100 to 1M vectors), with 10,000 queries per scale, measuring indexing time, latency (p50, p95, p99), throughput (QPS), RAM and Recall@10. Each replica restarts the container.

```bash
python3 scripts/benchmark_base_qdrant.py --metric l2
python3 scripts/benchmark_base_pgvector.py --metric l2
python3 scripts/benchmark_base_chromadb.py --metric l2
```

In Qdrant, indexing is disabled during the upload and enabled afterwards with a 1 KB threshold, so that the HNSW index is built at every scale (with the default 20,000 KB threshold, collections of up to 100,000 vectors are searched exhaustively).

To compare this protocol with the one used in the batch insertion experiment (Step 4), `benchmark_base_qdrant.py` accepts `--protocolo lote`: it repeats only the 100,000-vector scale (10 replicates) with an `indexing_threshold` of 1,000 KB, so the index is built during the upload, and writes `results_qdrant_<metric>_protocolo_lote.csv` without changing the base benchmark file.

```bash
python3 scripts/benchmark_base_qdrant.py --metric l2 --protocolo lote
```

To separate the cost of the `qdrant-client` library, `--cliente http` repeats only the 1M-vector scale (10 replicas) with the queries, warm-up included, sent as direct HTTP requests. Insertion and indexing still use `qdrant-client`, so the times remain comparable. It writes `results_qdrant_<metric>_http.csv` (row "Qdrant (HTTP direto)" in Tables 4.1 and 4.2).

```bash
python3 scripts/benchmark_base_qdrant.py --metric l2 --cliente http
```

To measure the effect of segments, `--segmentos 1` repeats only the 1M-vector scale (10 replicas) with the collection created with `default_segment_number = 1`, so that the index is a single HNSW graph, as in pgvector and ChromaDB. The collection ends with 2 segments: one with all the vectors indexed and an empty one, which Qdrant keeps for new writes. The number of segments after indexing is recorded in the `Segments` column. It writes `results_qdrant_<metric>_1seg.csv` (Table 4.4).

```bash
python3 scripts/benchmark_base_qdrant.py --metric l2 --segmentos 1
```

### Step 3: Parameter Optimization
To map the efficiency surfaces and find, under a latency constraint, the configuration with the highest recall for `m` ∈ {16, 24, 32} and `ef_search` ∈ {64, 128, 256} (maintaining `ef_construction=200`). Each configuration is measured once, with 1,000 queries.

```bash
python3 scripts/otimizacao_qdrant.py --metric l2
python3 scripts/otimizacao_pgvector.py --metric l2
python3 scripts/otimizacao_chromadb.py --metric l2
```

To measure the variability between runs, the values of `m` of the selected configurations, and of those used in the recall-matched comparison, were measured three more times (Table 4.17). `--m` limits the run to the given values of `m` (each with the three values of `ef_search`), rebuilds the index and writes `<file>_rep<N>.csv` without changing the original file:

```bash
python3 scripts/otimizacao_qdrant.py --metric l2 --m 16 24 --replica 1
```

`otimizacao_qdrant_memoria_apos_reinicio.py` and `otimizacao_qdrant_memoria_sem_reinicio.py` repeat Qdrant's optimization with the two ways of reading the container's memory used by earlier versions of the script. The thesis uses them to explain a reading of about 8 GiB in an earlier run (Section 4.1.4); their results, and those of the earlier run, are in `results/optimization/leitura_8gib/`.

### Step 4: Complementary Scenarios
Test specific production scenarios. Each script exists for the three engines (`qdrant`, `pgvector`, `chromadb`):

* **Disk Usage:** `python3 scripts/disco_qdrant.py --metric l2`. `disco_chromadb.py` empties the ChromaDB volume before measuring and also records the size of each index file. `disco_pgvector.py` must run **after** Step 1: it recreates the `disk_test_<metric>` tables with ids starting at 0, as in the ground truth files. For the replicas (Table 4.25), each script was run three more times and its files renamed to `disk_<engine>_<metric>_rep<N>.csv` (in ChromaDB, also `disk_chromadb_ficheiros_indice_<metric>_rep<N>.csv`).
* **Detailed Latency:** `python3 scripts/latencia_qdrant.py --metric l2` (5 replicas × 10,000 queries). With `--keepalive`, `latencia_qdrant.py` creates the client with `limits=httpx.Limits(max_keepalive_connections=20)`, so that it reuses connections, and writes `latencias_qdrant_<metric>_keepalive*.csv` (Table 4.9); `--sufixo _controlo` measures the default client again in the same session without replacing the files of the main campaign.
* **Batch Ingestion:** `python3 scripts/lote_inserir_qdrant.py --metric l2` (100,000 vectors, batches of 100 to 50,000, 3 replicas).
* **Cold Start vs. Warm Cache:** `python3 scripts/arranque_frio_qdrant.py --metric l2` (10 replicas). In Qdrant, keep only the collection being measured, because Qdrant loads every collection at startup.
* **Concurrency Scaling (1 to 32 client processes):** `python3 scripts/escalabilidade_qdrant.py --metric l2` (3 replicas). Qdrant is queried through direct HTTP requests, because `qdrant-client` 1.9.2 limited the throughput; `escalabilidade_chromadb_http.py` measures ChromaDB in the same way. The scripts also record, at each level, the CPU time of the client processes and the use of the whole machine (`psutil`), and write `resultados_concorrencia_<engine>_<metric>_cpu.csv` (Table 4.30). The throughput of the main campaign (Tables 4.27 and 4.28) is in the files without the `_cpu` suffix, written by the previous version of the scripts, which did not record the CPU. `escalabilidade_qdrant.py` also writes the number of segments of the collection before and after the run to `resultados_concorrencia_qdrant_<metric>_<suffix>_segmentos.txt`.

**Client and server on separate cores (Table 4.31).** To check how much of each plateau comes from sharing the host with the client, the levels of 8, 16 and 32 processes were repeated with the containers on cores 2 and 3 and the client on cores 0 and 1. Restore the containers to the 4 cores at the end:

```bash
docker update --cpuset-cpus 2,3 qdrant pgvector chromadb
taskset -c 0,1 python3 scripts/escalabilidade_qdrant.py --metric l2 --niveis 8 16 32 --sufixo _isolado
docker update --cpuset-cpus 0-3 qdrant pgvector chromadb
```

**Qdrant segments.** The number of segments of a Qdrant collection is not set by the scripts and changed between creations with the same data (3 or 4 at 1M vectors). With 3 segments, the concurrent throughput in L2 was about 20% higher than with 4. Check it before comparing runs:

```bash
curl -s http://localhost:6333/collections/disk_test_l2 | grep -o '"segments_count":[0-9]*'
```

### Step 5: Diagnostics
The diagnostic scripts support specific statements of the thesis:

```bash
python3 scripts/diagnostico_qdrant.py --metric l2                          # qdrant-client vs. direct HTTP vs. server time (Table 4.9)
python3 scripts/diagnostico_pgvector_servidor.py --metric l2 --perfil omissao  # pgvector client latency vs. server time (Table 4.10)
python3 scripts/diagnostico_pedido_vazio.py --motor chromadb --metric l2      # server time estimated from an empty request (Table 4.11)
python3 scripts/diagnostico_serializacao_pgvector.py                        # size and preparation time of the vectors sent by pgvector
python3 scripts/diagnostico_concorrencia.py                                 # threads vs. processes, qdrant-client vs. HTTP (Table 4.26)
python3 scripts/diagnostico_concorrencia.py --keepalive                     # Qdrant: qdrant-client with and without keep-alive vs. HTTP (Section 4.1.8)
```

`diagnostico_pgvector_servidor.py` measures each query once per pass, after a restart and the same warm-up as the detailed latency experiment: client latency alone, `EXPLAIN (ANALYZE, BUFFERS)` with `track_io_timing`, and client latency with the statement duration logged by PostgreSQL. It replaces `diagnostico_pgvector.py`, kept for reference, which ran `EXPLAIN ANALYZE` right after the same query, when the pages it needed were already in `shared_buffers`, and therefore measured a different cache state (Section 4.1.2).

`diagnostico_pedido_vazio.py` estimates the server time of ChromaDB, which does not report it, as the difference between the latency of a query and that of a request that does no search (`/api/v2/heartbeat`), sent alternately in the same session. Run it also with `--motor qdrant` and `--motor pgvector`, where the server time is known, to validate the estimate.

### Step 6: Sensitivity Analysis of pgvector (Section 4.1.9)
Repeats pgvector's base benchmark at 1M vectors with the memory sized for the data, in the `pgvector-tuned` container (`--perfil afinado`, 10 replicas). The profile `controlo` measures the default configuration again in the same period (10 replicas), and the profiles `buffers` and `mwm` complete a 2x2 design in L2 (3 replicas each) that separates the effect of `shared_buffers` from that of `maintenance_work_mem`. In every profile except the default one, the script checks the parameters with `SHOW` and records pgvector's notice when the HNSW graph no longer fits in `maintenance_work_mem` (`results_pgvector_<metric>_<profile>_avisos.txt`).

```bash
docker compose -f docker/pgvector-tuned-compose.yml up -d
python3 scripts/benchmark_base_pgvector.py --metric l2 --perfil afinado    # shared_buffers 2 GB, maintenance_work_mem 2 GB
python3 scripts/benchmark_base_pgvector.py --metric l2 --perfil controlo   # default configuration, measured again
python3 scripts/benchmark_base_pgvector.py --metric l2 --perfil buffers    # shared_buffers 2 GB, maintenance_work_mem 1 GB (L2 only)
python3 scripts/benchmark_base_pgvector.py --metric l2 --perfil mwm        # shared_buffers 128 MB, maintenance_work_mem 2 GB (L2 only)
python3 scripts/diagnostico_pgvector_servidor.py --metric l2 --perfil afinado --construir
python3 scripts/otimizacao_pgvector.py --metric l2 --perfil afinado --m 16 --ef-search 64 80 96 112 128 --replica 1
```

Run `afinado`, `controlo` and the diagnostic for both metrics. The last command, run three times per metric (`--replica 1` to `3`; in Cosine, `--ef-search 64 96 104 112`), finds the `ef_search` at which pgvector reaches the Recall@10 of Qdrant, in the protocol of the parameter optimization (Table 4.35).

### Step 7: Statistical Analysis and Figures
Once the CSV results are generated, run the statistical analysis script on the base benchmark results. It computes the medians of the replicas and compares the engines with the exact Mann-Whitney U test, with Holm's correction for multiple comparisons, Cliff's delta and the Hodges-Lehmann estimator. The other analysis scripts apply the same tests, or summarise the replicas, for the complementary experiments:

```bash
python3 scripts/analise_estatistica.py results/benchmark_base       # Tables 4.1, 4.2, 4.5 and 4.6
python3 scripts/analise_protocolo_lote.py results/benchmark_base    # Table 4.3
python3 scripts/analise_qdrant_http.py results/benchmark_base       # Qdrant with direct HTTP requests (Tables 4.1 and 4.2)
python3 scripts/analise_qdrant_segmentos.py results/benchmark_base  # Qdrant with a single segment holding data (Table 4.4)
python3 scripts/analise_replicas.py results                         # replicas of RAM, optimization and disk (Tables 4.14, 4.17 and 4.25)
python3 scripts/analise_pgvector_afinado.py results/pgvector_sensitivity          # Section 4.1.9 (Table 4.32)
python3 scripts/analise_pgvector_2x2.py results/pgvector_sensitivity --metric l2   # Table 4.33
python3 scripts/analise_otimizacao_pgvector_afinado.py --metric L2 --pasta results/pgvector_sensitivity   # Table 4.35 (also --metric Cosine)
python3 scripts/gerar_figuras.py --dados results --saida figures
```
`gerar_figuras.py` writes the LaTeX (pgfplots) code of the ten figures of Chapter 4, included in the thesis with `\input{figuras/<name>.tex}` (in this repository, they are in `figures/`).

Figures 2.1 (exact vs. approximate search) and 2.3 (Euclidean distance and cosine similarity) are drawn with Matplotlib and saved to `images/`:

```bash
python3 scripts/gerar_figura_pesquisa.py
python3 scripts/gerar_figura_metricas.py
```
## Limitations and Notes

### Limitations of the results
These limitations are discussed in Section 5.6 of the thesis. They define the conditions under which the results above are valid.

* **Scope of the evaluation:** 128-dimensional vectors (SIFT1M), up to 1 million vectors, a single server and read-only workloads. Embeddings from current language models have 768 to 1,536 dimensions, where index size, distance cost and compression behave differently. Distributed deployments and mixed read/write workloads were not evaluated.
* **pgvector with PostgreSQL's default configuration:** `shared_buffers` is 128 MB, so the table (558 MiB) and the HNSW index (782 MiB) at 1M vectors do not fit in PostgreSQL's cache. With the memory sized for the data, pgvector's latency fell by 65% and its index build time to about half, at the cost of about 2 GB of reserved memory, but this was evaluated only in the base benchmark at 1M vectors (Section 4.1.9). The results for concurrency, cold start, RAM profiling, disk usage and batch insertion apply only to the default configuration, and the analysis does not cover scales at which the data no longer fit in memory.
* **Latency includes the client:** latencies are measured in the Python client and include each engine's client library and the transport. The benchmark client runs on the same host and shares its 4 cores with the engines; under concurrency, Qdrant's client takes about 40% of the machine, so its plateau underestimates the server's capacity. With the client and the servers on separate cores, the ranking of the engines did not change, but Qdrant's client came close to the limit of its two cores, so that value is also a lower bound on the server's capacity (Section 4.1.8). The server-side time was measured for Qdrant and pgvector and, for ChromaDB, only estimated from an empty request, a method that exceeds the measured server time of Qdrant and pgvector by 0.23 to 0.34 ms (Section 4.1.2).
* **Client libraries matter:** `qdrant-client` 1.9.2 showed a slower latency level for part of the queries and limited the throughput under concurrency to a little over half of what the same server reaches with direct HTTP requests. Qdrant was therefore queried through direct HTTP requests in the concurrency experiments; ChromaDB was measured both ways. The slower latency level comes from the default configuration of `qdrant-client`, which disables keep-alive when the server is `localhost` or `127.0.0.1`, so every query opens a new TCP connection. Creating the client with `limits=httpx.Limits(max_keepalive_connections=20)` removes it and brings the latency within 0.1 ms of direct HTTP requests (Section 4.1.2; [qdrant-client issue #1696](https://github.com/qdrant/qdrant-client/issues/1696)). The concurrency experiments were not repeated with this setting.
* **Memory figures count the page cache only in part:** RAM values come from `docker stats` and the cgroup statistics, which count the operating system's file cache only in part and depending on the history of the host: in pgvector's diagnostic, the pages stayed in memory after a container restart but were no longer counted (Section 4.1.9). This favours pgvector with the default configuration, which serves its queries from that cache, and prevents comparing the memory totals of its two configurations.
* **Few replicas in some experiments:** each configuration of the parameter optimization was measured once, and only the selected values of `m` were replicated three times. RAM profiling and disk usage have one representative run and three additional replicas. Small differences in these experiments, such as optimization choices that differ by 0.01 to 0.05 percentage points of recall, should be read as indicative.
* **Segments of Qdrant's collections:** the number of segments changed between creations with the same data and parameters (3 or 4 at 1M vectors) and changes the concurrent throughput by about 20%; it was not recorded in the main campaign. The concurrency values were reproduced with a collection of 4 segments.
* **Qdrant's Recall@10 depends on the number of graphs:** in the default configuration, each segment has its own HNSW graph and every query searches all of them, so with the same `m`, `ef_construction` and `ef_search` Qdrant does more search work than pgvector and ChromaDB, which have a single graph. With the collection in a single segment holding data, Recall@10 fell from 98.83% to 96.99% in L2 (from 98.82% to 96.98% in Cosine), below pgvector, and the p50 latency from 2.02 ms to 1.87 ms (Table 4.4). The conclusions of the comparison at the same Recall@10 (Table 4.18) still hold.
* **Engine versions:** Qdrant 1.9.4 (2024) is older than the pgvector (0.8.1) and ChromaDB (1.5.5) versions evaluated. Later versions of Qdrant and of its client may perform differently. In an exploratory diagnostic (L2, 1M vectors, 5 replicas, latency only), the median with Qdrant 1.20.1 was about 2.13 ms through `qdrant-client` 1.20.0 and 1.50 ms through direct HTTP requests, against 2.01 ms and 1.75 ms with 1.9.4 ([qdrant-client issue #1696](https://github.com/qdrant/qdrant-client/issues/1696)).
* **Two campaigns:** the experiments were run in two campaigns. Only the final one (with the `performance` CPU governor and the corrected protocols) is reported in the thesis and included in this repository. The only exception is the log of an earlier run of Qdrant's optimization, in `results/optimization/leitura_8gib/`, which the thesis discusses in Section 4.1.4.

### Practical notes for reproduction
Issues found while running the experiments, which affect anyone repeating them:

* **ChromaDB does not delete the index files of dropped collections.** They accumulate in the volume (up to several tens of gigabytes during the thesis) and change disk and memory measurements. The scripts that create collections empty the volume when they start (see *How to Run the Benchmarks*).
* **ChromaDB must be restarted between replicas.** Without a restart, the memory of dropped collections is not released and the idle value keeps rising.
* **Qdrant only indexes segments larger than `indexing_threshold`** (20,000 KB by default, about 40,000 vectors per segment). Collections of up to 100,000 vectors are otherwise searched exhaustively, without HNSW. The scripts lower the threshold so that the index is always built.
* **Qdrant loads every collection at startup.** Keep only the collection being measured in the cold start experiment.
* **The number of Qdrant segments is not fixed.** It results from how the optimizer merges segments during indexing and changed between creations of the same collection (3 or 4 at 1M vectors), with about 20% difference in concurrent throughput. Record `segments_count` before comparing runs (see Step 4).
* **pgvector needs the operator class of the metric** (`vector_l2_ops` or `vector_cosine_ops`); otherwise PostgreSQL ignores the HNSW index and runs a sequential scan. The scripts check the query plan before measuring.
* **pgvector ids must start at 0,** as in the ground truth files. Run `disco_pgvector.py` after the RAM profiling scripts, which create tables with ids starting at 1.
* **The client-side preparation of the vectors matters in pgvector:** normalised vectors (Cosine) produce text 3.6 times larger than the integer SIFT values (L2), which explains most of the slower Cosine ingestion (Section 4.1.5).
* **Use the `performance` CPU governor.** The throughput of ChromaDB with batches of 100 vectors was about 40% higher with `performance` than with `powersave` (1,734 vs. 1,240 vec/s), the largest difference observed between the two modes.
* **Startup time has a resolution of about 0.1 s,** because the scripts check every 0.1 s whether the engine is ready. For the same reason, Qdrant's index time of 0.41 s at 100 and 1,000 vectors does not measure the index build.
* **Volume names depend on the folder that contains the compose files** (`<folder>_<volume>`). Check them with `docker volume ls` if the compose files are in a folder other than `docker/`.

## Repository Structure

* `docker/`: Docker Compose files ensuring hardware parity (4 CPUs, 8 GiB RAM), including `pgvector-tuned-compose.yml`, used only in the sensitivity analysis of pgvector.
* `scripts/`: All Python scripts (dataset preparation, ingestion, benchmarking, profiling, diagnostics, analysis and figures).
* `results/`: Final CSV files, one folder per experiment (`benchmark_base`, `latency`, `ram_profiling`, `optimization`, `batch_insertion`, `cold_warm`, `disk`, `concurrency`, `pgvector_sensitivity`). [`results/README.md`](results/README.md) explains every column and the thesis table or figure each file is used in.
* `figures/`: LaTeX code of the Chapter 4 figures, generated from `results/`.
* `docs/`: Dataset preparation notes and the architecture diagram.

## Citation
If you use this benchmark data or methodology in your research, please refer to the original thesis:
> Caneira, F. D. M. M. (2026). *Análise Comparativa de SGBDV: Benchmark Experimental entre Qdrant, pgvector e ChromaDB.* Master's thesis, Universidade Politécnica de Santarém.
