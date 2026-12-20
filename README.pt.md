# Benchmark Qdrant vs pgvector vs ChromaDB

[English](README.md) | **Português**

![Arquitetura experimental](docs/architecture_diagram.png)

## Visão geral
Este repositório contém o código e os dados experimentais da dissertação de Mestrado **"Análise Comparativa de SGBDV: Benchmark Experimental entre Qdrant, pgvector e ChromaDB"** (Francisco Caneira, Universidade Politécnica de Santarém, 2026).

Avalia o desempenho, a eficiência no uso de recursos (RAM e disco) e os *trade-offs* operacionais de três paradigmas de bases de dados vetoriais:
1. **Motor vetorial nativo:** Qdrant 1.9.4 (`qdrant-client` 1.9.2)
2. **Extensão relacional:** pgvector 0.8.1 sobre PostgreSQL 16
3. **Arquitetura híbrida (*wrapper*):** ChromaDB 1.5.5, um servidor em Rust que combina o índice do hnswlib (C++) com o SQLite para os metadados (cliente `chromadb` 1.5.5)

Todos os ensaios usam o **dataset SIFT1M** (1 milhão de vetores de 128 dimensões) e o **algoritmo HNSW**, com os mesmos parâmetros nos três motores (`m=16`, `ef_construction=200`, `ef_search=64`), nas métricas **Distância L2** e **Similaridade de Cosseno**.

Cada valor da tese vem de um ficheiro CSV em `results/`, produzido por um script em `scripts/`.

## Principais resultados
Resultados à escala de um milhão de vetores, para cada métrica (Tabelas 4.36 e 4.37 da tese). A negrito, o melhor valor de cada linha.

**Métrica L2**

| | Qdrant | ChromaDB | pgvector |
|---|---:|---:|---:|
| Tempo até a coleção estar pronta a pesquisar (s) | **317,7** | 460,2 | 1 099,2 |
| Latência p50 (ms) | **2,02** | 2,45 | 4,34 |
| Latência p95 (ms) | **2,25** | 2,94 | 5,14 |
| Recall@10 (%) | **98,83** ² | 96,35 | 97,72 |
| *Throughput* sequencial (QPS) | **493** | 398 | 241 |
| *Throughput* máximo sob concorrência (QPS) | **1 448** | 676 | 533 |
| Inserção em lote, 100 000 vetores (vec/s) | **5 797** | 4 435 | 3 029 |
| RAM: acréscimo máximo durante a indexação (MiB) | 1 553 | **1 052** | 1 224 |
| RAM: acréscimo no fim da indexação (MiB) | 1 267 | 1 052 | **197** ¹ |
| Disco sem o WAL (MiB) | **384,9** | 795,5 | 1 361,6 |
| Arranque a frio: do arranque do contentor à primeira resposta (s) | 5,16 | 4,70 | **0,86** |
| Arranque a frio: tempo adicional nas 1 000 consultas (s) | **0,02** | 5,08 | 10,88 |

**Similaridade de Cosseno**

| | Qdrant | ChromaDB | pgvector |
|---|---:|---:|---:|
| Tempo até a coleção estar pronta a pesquisar (s) | **297,5** | 456,4 | 1 168,1 |
| Latência p50 (ms) | **1,97** | 2,53 | 4,44 |
| Latência p95 (ms) | **2,21** | 2,96 | 5,26 |
| Recall@10 (%) | **98,82** ² | 96,36 | 97,72 |
| *Throughput* sequencial (QPS) | **506** | 385 | 236 |
| *Throughput* máximo sob concorrência (QPS) | **1 516** | 677 | 529 |
| Inserção em lote, 100 000 vetores (vec/s) | **5 902** | 4 466 | 2 552 |
| RAM: acréscimo máximo durante a indexação (MiB) | 1 396 | **1 041** | 1 225 |
| RAM: acréscimo no fim da indexação (MiB) | 1 236 | 1 041 | **197** ¹ |
| Disco sem o WAL (MiB) | **463,3** | 795,5 | 1 361,8 |
| Arranque a frio: do arranque do contentor à primeira resposta (s) | 5,82 | 4,70 | **0,88** |
| Arranque a frio: tempo adicional nas 1 000 consultas (s) | **0,02** | 5,12 | 10,85 |

Medianas de 10 réplicas no *benchmark* de base (tempo até a coleção estar pronta, latência, *recall* e *throughput* sequencial) e no arranque a frio, e de 3 réplicas na inserção em lote e na concorrência; uma execução representativa no perfil de RAM e no disco (no disco do Qdrant, três medições, apresentando-se a última), cuja ordenação dos motores três réplicas adicionais confirmam (Tabelas 4.14 e 4.25 da tese). As linhas de latência vêm do *benchmark* de base; o ensaio de latência detalhada (5 réplicas, Secção 4.1.2) não está resumido aqui, porque o seu p95 mais alto no Qdrant reflete a configuração por omissão da biblioteca `qdrant-client`, que abre uma ligação TCP nova em cada consulta a um servidor local (Secção 4.1.2). MB e GB são unidades binárias (2^20 e 2^30 bytes), como na tese. A escolha da métrica não altera a ordenação dos motores em nenhuma linha.

¹ O pgvector serve as consultas a partir da *cache* de ficheiros do sistema operativo, que esta medição só conta em parte: o valor é a memória que o processo mantém, e não a de que precisa para servir as consultas.

² Com a configuração por omissão do Qdrant, a coleção tem vários segmentos, cada um com o seu grafo HNSW, e a consulta percorre-os todos. Com um único segmento com dados, como o grafo único do pgvector e do ChromaDB, o Recall@10 do Qdrant desce para 96,99% em L2 e 96,98% em Cosseno, abaixo do pgvector, e a latência p50 para 1,87 ms e 1,79 ms (Tabela 4.4).

* **Qdrant:** Tem o menor tempo de indexação, a menor latência, o maior *throughput* (cerca de 500 QPS em regime sequencial e 1 450 QPS sob concorrência) e o menor consumo de disco. O custo está na memória: o maior pico durante a indexação, que se mantém perto de 1,2 GiB depois dela. É também o motor mais lento a ficar disponível após um reinício, porque carrega o índice inteiro no arranque. Sob concorrência, o cliente de *benchmark* ocupa 1,6 a 1,9 dos 4 núcleos da máquina, pelo que o patamar do Qdrant subestima a capacidade do seu servidor (Secção 4.1.8). O Recall@10 mais elevado vem dos vários grafos que pesquisa na configuração por omissão (nota ²).
* **pgvector:** É o motor mais rápido até 100 000 vetores, mas, a um milhão de vetores, tem a maior latência e o maior tempo de indexação. É o que menos memória mantém depois da indexação (cerca de 0,2 GiB) e o que responde primeiro após um reinício. Este valor de memória só conta em parte a *cache* de ficheiros do sistema operativo, a partir da qual o pgvector serve as consultas (cerca de 1,3 GiB para a tabela e o índice). Estes resultados usam a configuração por omissão do PostgreSQL (`shared_buffers` de 128 MB), com o `maintenance_work_mem` de 1 GB definido pelos scripts para a construção do índice. Numa análise de sensibilidade do *benchmark* de base a um milhão de vetores (Secção 4.1.9), com a memória dimensionada para os dados (`shared_buffers` e `maintenance_work_mem` de 2 GB), o p50 desceu de cerca de 4,4 ms para cerca de 1,5 ms (1,50 ms em L2 e 1,58 ms em Cosseno), abaixo da latência do Qdrant com o mesmo `ef_search`, mas com menor Recall@10, e o tempo de construção do índice desceu para cerca de metade, por efeito do `maintenance_work_mem` (Tabela 4.33); com o mesmo Recall@10, os dois motores ficam próximos. O custo é cerca de 2 GB de memória reservada para os `shared_buffers`.
* **ChromaDB:** Fica entre os outros dois motores na maioria das dimensões, com o menor pico de memória durante a indexação, mas o Recall@10 mais baixo. A primeira consulta após um reinício demora cerca de 4 s, enquanto carrega o índice. Consultado por pedidos HTTP diretos, atinge o mesmo patamar de *throughput* que através da biblioteca cliente, pelo que o patamar vem do servidor.

O Capítulo 4 e a matriz de decisão do Capítulo 5 da tese apresentam a análise completa, e a secção [Limitações e avisos](#limitações-e-avisos), mais abaixo, as condições em que estes resultados são válidos.

## Requisitos
Para reproduzir os ensaios em ambientes isolados (como na tese), é preciso:
* **Sistema operativo:** Linux (recomenda-se o Ubuntu Server 24.04 LTS)
* **Docker Engine:** `docker-ce 29.3.0` ou equivalente, com suporte para `cgroups v2` na limitação de recursos
* **Python:** versão 3.12
* ***Hardware*:** A tese usou um Intel Core i5-7400 (4 núcleos) com 16 GiB de RAM. Cada contentor está limitado a uma quota de 4 CPUs (`cpus: 4`) e a 8 GiB de RAM sem *swap* (`mem_limit` e `memswap_limit`). O cliente de *benchmark* corre no mesmo anfitrião e partilha os seus núcleos.
* **Modo de frequência do CPU:** Todos os ensaios finais usaram o modo `performance` (a configuração perde-se ao reiniciar a máquina):
  ```bash
  echo performance | sudo tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor
  ```
* **`sudo` sem palavra-passe para limpar a *page cache***, usado pelos ensaios de monitorização da RAM e de arranque a frio (os scripts do arranque a frio param se não a conseguirem limpar). Abre o ficheiro sudoers com `sudo visudo` e acrescenta, substituindo `<utilizador>` pelo teu nome de utilizador:
  ```
  <utilizador> ALL=(ALL) NOPASSWD: /bin/sh -c echo 3 > /proc/sys/vm/drop_caches
  ```

## Instalação

### 1. Instalar o Docker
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

### 2. Iniciar os contentores
O repositório inclui a configuração de cada motor, tal como no Apêndice A da tese. Cada motor corre no seu próprio contentor, limitado a uma quota de 4 CPUs e a 8 GiB de RAM. Com o `memswap_limit` igual ao `mem_limit`, os contentores não podem usar *swap*: um contentor que exceda o limite de memória falha, em vez de passar a usar o disco. A quota de CPU não reserva núcleos: os contentores partilham os 4 núcleos do servidor com o sistema operativo e com o cliente de *benchmark*.

```bash
# Iniciar o Qdrant
docker compose -f docker/qdrant-compose.yml up -d

# Iniciar o pgvector
docker compose -f docker/pgvector-compose.yml up -d

# Iniciar o ChromaDB
docker compose -f docker/chromadb-compose.yml up -d
```

A análise de sensibilidade do pgvector (Passo 6) usa um quarto contentor, o `pgvector-tuned` (Apêndice A.2 da tese). Tem a mesma imagem e os mesmos limites do `pgvector`, responde na porta 5433, para os dois poderem coexistir, tem um volume próprio (`docker_pgvector_tuned_data`) e define `shared_buffers` de 2 GB, `effective_cache_size` de 6 GB e `maintenance_work_mem` de 2 GB. Inicia-o para esse passo e para-o durante os outros ensaios:

```bash
docker compose -f docker/pgvector-tuned-compose.yml up -d
docker stop pgvector-tuned
```

O Docker Compose dá a cada volume o nome `<pasta>_<volume>`, a partir da pasta onde estão os ficheiros do Compose, por isso estes comandos criam os volumes `docker_qdrant_data`, `docker_pgvector_data` e `docker_chromadb_data`. São os nomes usados pelo `monitorizar_ram.py` e pelos comandos abaixo; se mudares os ficheiros do Compose para outra pasta, confirma os nomes com `docker volume ls`.

Confirma que os serviços estão a correr e que os limites estão aplicados:

```bash
docker ps
docker inspect qdrant | grep -i memory
docker inspect pgvector | grep -i memory
docker inspect chromadb | grep -i memory
```

### 3. Criar o ambiente virtual Python
```bash
sudo apt install python3-venv python3-full -y
python3 -m venv ambiente-virtual
source ambiente-virtual/bin/activate

pip install --upgrade pip
pip install -r requirements.txt
```

Instala as bibliotecas cliente oficiais e as outras bibliotecas usadas pelos scripts (`qdrant-client`, `psycopg2`, `pgvector`, `chromadb`, `requests`, `httpx`, `numpy`, `scipy`, `docker`, `psutil`, `tqdm`).

### 4. Descarregar e preparar o dataset SIFT1M
Descarrega o dataset do [corpus TEXMEX do INRIA](http://corpus-texmex.irisa.fr/) e prepara-o com quatro scripts, por esta ordem:

```bash
wget ftp://ftp.irisa.fr/local/texmex/corpus/sift.tar.gz
tar -xvzf sift.tar.gz                       # cria a pasta sift/ com os ficheiros .fvecs e .ivecs

python3 scripts/converter_sift.py             # .fvecs/.ivecs -> sift/sift_base.npy, sift_query.npy, sift_gt.npy
python3 scripts/gerar_subconjuntos.py         # os primeiros N vetores -> sift/subsets/sift_base_<N>.npy
python3 scripts/gerar_ground_truth_l2.py      # vizinhos exatos (L2) -> sift/gt/gt_<N>.npy
python3 scripts/gerar_ground_truth_cosseno.py # vizinhos exatos (Cosseno) -> sift/gt_cosine/gt_<N>.npy
```

Ou, de uma vez (transferência, extração, os quatro scripts e uma verificação final dos ficheiros):

```bash
python3 scripts/preparar_dados.py
```

Isto cria a estrutura que todos os scripts de ensaio esperam, a partir da raiz do repositório:

```
sift/sift_query.npy                  10 000 consultas
sift/subsets/sift_base_<N>.npy       os primeiros N vetores da base, N = 100, 1000, 10000, 100000, 1000000
sift/gt/gt_<N>.npy                   os 10 vizinhos mais próximos (L2) de cada consulta, em cada subconjunto
sift/gt_cosine/gt_<N>.npy            o mesmo para a Similaridade de Cosseno
```

Os subconjuntos são determinísticos (os primeiros N vetores). O SIFT1M só inclui o *ground truth* do conjunto completo em L2, por isso o `gerar_ground_truth_l2.py` (L2) e o `gerar_ground_truth_cosseno.py` (Cosseno) calculam o de cada subconjunto por pesquisa exata. O ficheiro [`docs/DATASET.md`](docs/DATASET.md) tem os pormenores. A pasta `sift/` não é versionada.

## Como executar os ensaios

Todos os ensaios são orquestrados em Python. Executa os scripts a partir da **raiz do repositório**. Cada script de ensaio aceita `--metric l2` ou `--metric cosine` e escreve os seus CSV na pasta atual; as versões finais desses ficheiros estão em `results/`.

Não existe um orquestrador central: cada script é executado individualmente, para cada motor e métrica, pela ordem abaixo. Antes de cada ensaio, confirma que os motores contêm apenas o que o ensaio espera.

**Limpeza do volume do ChromaDB (passo fixo).** O servidor do ChromaDB não apaga os ficheiros do índice das coleções removidas, por isso os scripts do ChromaDB que criam coleções (`benchmark_base_chromadb.py`, `otimizacao_chromadb.py`, `lote_inserir_chromadb.py` e `disco_chromadb.py`) esvaziam o volume no início, através do `scripts/volume_chromadb.py`, e o `monitorizar_ram.py` esvazia-o sempre que o contentor é o `chromadb`. A limpeza apaga **todas** as coleções da instância, incluindo as `disk_test_<métrica>`. Os ensaios de latência, arranque a frio e concorrência, e o diagnóstico do pedido vazio do Passo 5, leem a coleção `disk_test_<métrica>`, por isso têm de ser executados logo a seguir ao script que a cria (o Passo 1 ou o `disco_chromadb.py`), sem nenhum dos scripts acima pelo meio. A opção `--keep-volume` (nos três primeiros) salta a limpeza. Para esvaziar o volume à mão:

```bash
python3 scripts/volume_chromadb.py
```

### Passo 1: Inserção dos dados e monitorização da RAM
Insere o milhão de vetores em cada motor enquanto o `scripts/monitorizar_ram.py` regista a memória do contentor. O monitor reinicia o contentor, espera que o serviço responda, executa o script de inserção indicado em `--cmd` e lê o `docker stats` (cerca de 3 em 3 s) até ele terminar. A opção `--clean` esvazia antes o volume do contentor, para o registo partir de um estado limpo (no ChromaDB, o volume é sempre esvaziado).

```bash
sync; sudo sh -c 'echo 3 > /proc/sys/vm/drop_caches'
python3 scripts/monitorizar_ram.py --container qdrant --output ram_qdrant_l2.csv --clean \
        --cmd "python3 scripts/ram_inserir_qdrant.py --metric l2"
```

Repete para o `pgvector` e o `chromadb`, e com `--metric cosine`. Os scripts de inserção criam também as coleções `disk_test_<métrica>`, usadas nos Passos 4 e 5.

A tese apresenta uma execução representativa de cada combinação (Tabelas 4.12 e 4.13) e três réplicas adicionais (Tabela 4.14), registadas com `--output ram_<motor>_<métrica>_rep<N>.csv`.

### Passo 2: *Benchmark* de base
10 réplicas em cinco escalas (de 100 a 1M vetores), com 10 000 consultas por escala, medindo o tempo de indexação, a latência (p50, p95, p99), o *throughput* (QPS), a RAM e o Recall@10. Cada réplica reinicia o contentor.

```bash
python3 scripts/benchmark_base_qdrant.py --metric l2
python3 scripts/benchmark_base_pgvector.py --metric l2
python3 scripts/benchmark_base_chromadb.py --metric l2
```

No Qdrant, a indexação é desativada durante a inserção e ativada no fim com um limiar de 1 KB, para o índice HNSW ser construído em todas as escalas (com o limiar por omissão, de 20 000 KB, as coleções até 100 000 vetores são pesquisadas de forma exaustiva).

Para comparar este protocolo com o do ensaio de inserção em lote (Passo 4), o `benchmark_base_qdrant.py` aceita `--protocolo lote`: repete só a escala de 100 000 vetores (10 réplicas) com o `indexing_threshold` de 1 000 KB, em que o índice é construído durante a inserção, e escreve `results_qdrant_<métrica>_protocolo_lote.csv`, sem alterar o ficheiro do *benchmark* de base.

```bash
python3 scripts/benchmark_base_qdrant.py --metric l2 --protocolo lote
```

Para separar o custo da biblioteca `qdrant-client`, a opção `--cliente http` repete só a escala de um milhão de vetores (10 réplicas), com as consultas, incluindo o aquecimento, feitas por pedidos HTTP diretos. A inserção e a indexação continuam a usar o `qdrant-client`, para os tempos ficarem comparáveis. Escreve `results_qdrant_<métrica>_http.csv` (linha "Qdrant (HTTP direto)" das Tabelas 4.1 e 4.2).

```bash
python3 scripts/benchmark_base_qdrant.py --metric l2 --cliente http
```

Para medir o efeito dos segmentos, a opção `--segmentos 1` repete só a escala de um milhão de vetores (10 réplicas) com a coleção criada com `default_segment_number = 1`, para o índice ser um único grafo HNSW, como no pgvector e no ChromaDB. A coleção fica com 2 segmentos: um com todos os vetores indexados e outro vazio, que o Qdrant mantém para novas escritas. O número de segmentos depois da indexação é registado na coluna `Segments`. Escreve `results_qdrant_<métrica>_1seg.csv` (Tabela 4.4).

```bash
python3 scripts/benchmark_base_qdrant.py --metric l2 --segmentos 1
```

### Passo 3: Otimização paramétrica
Mapeia as superfícies de eficiência e encontra, sob uma restrição de latência, a configuração com maior *recall* para `m` ∈ {16, 24, 32} e `ef_search` ∈ {64, 128, 256} (mantendo `ef_construction=200`). Cada configuração é medida uma vez, com 1 000 consultas.

```bash
python3 scripts/otimizacao_qdrant.py --metric l2
python3 scripts/otimizacao_pgvector.py --metric l2
python3 scripts/otimizacao_chromadb.py --metric l2
```

Para medir a variabilidade entre execuções, os valores de `m` das configurações selecionadas, e os das usadas na comparação com *recall* igualado, foram medidos mais três vezes (Tabela 4.17). A opção `--m` limita a execução aos valores de `m` indicados (cada um com os três valores de `ef_search`), reconstrói o índice e escreve `<ficheiro>_rep<N>.csv`, sem alterar o ficheiro original:

```bash
python3 scripts/otimizacao_qdrant.py --metric l2 --m 16 24 --replica 1
```

O `otimizacao_qdrant_memoria_apos_reinicio.py` e o `otimizacao_qdrant_memoria_sem_reinicio.py` repetem a otimização do Qdrant com as duas formas de ler a memória do contentor usadas em versões anteriores do script. A tese usa-os para explicar uma leitura de cerca de 8 GiB numa execução anterior (Secção 4.1.4); os seus resultados, e os dessa execução, estão em `results/optimization/leitura_8gib/`.

### Passo 4: Cenários complementares
Cada script existe para os três motores (`qdrant`, `pgvector` e `chromadb`):

* **Consumo de disco:** `python3 scripts/disco_qdrant.py --metric l2`. O `disco_chromadb.py` esvazia o volume do ChromaDB antes de medir e regista também o tamanho de cada ficheiro do índice. O `disco_pgvector.py` tem de ser executado **depois** do Passo 1: recria as tabelas `disk_test_<métrica>` com identificadores a começar em 0, como nos ficheiros do *ground truth*. Para as réplicas (Tabela 4.25), cada script foi executado mais três vezes e os seus ficheiros renomeados para `disk_<motor>_<métrica>_rep<N>.csv` (no ChromaDB, também `disk_chromadb_ficheiros_indice_<métrica>_rep<N>.csv`).
* **Latência detalhada:** `python3 scripts/latencia_qdrant.py --metric l2` (5 réplicas × 10 000 consultas). Com `--keepalive`, o `latencia_qdrant.py` cria o cliente com `limits=httpx.Limits(max_keepalive_connections=20)`, para reutilizar as ligações, e escreve `latencias_qdrant_<métrica>_keepalive*.csv` (Tabela 4.9); `--sufixo _controlo` volta a medir o cliente por omissão na mesma sessão, sem substituir os ficheiros da campanha principal.
* **Inserção em lote:** `python3 scripts/lote_inserir_qdrant.py --metric l2` (100 000 vetores, lotes de 100 a 50 000, 3 réplicas).
* **Arranque a frio vs. *cache* quente:** `python3 scripts/arranque_frio_qdrant.py --metric l2` (10 réplicas). No Qdrant, mantém apenas a coleção medida, porque o Qdrant carrega todas as coleções no arranque.
* **Escalabilidade sob concorrência (1 a 32 processos cliente):** `python3 scripts/escalabilidade_qdrant.py --metric l2` (3 réplicas). O Qdrant é consultado por pedidos HTTP diretos, porque o `qdrant-client` 1.9.2 limitava o *throughput*; o `escalabilidade_chromadb_http.py` mede o ChromaDB da mesma forma. Os scripts registam também, em cada nível, o tempo de CPU dos processos cliente e o uso de toda a máquina (`psutil`) e escrevem `resultados_concorrencia_<motor>_<métrica>_cpu.csv` (Tabela 4.30). O *throughput* da campanha principal (Tabelas 4.27 e 4.28) está nos ficheiros sem o sufixo `_cpu`, escritos pela versão anterior dos scripts, que não registava o CPU. O `escalabilidade_qdrant.py` regista ainda o número de segmentos da coleção antes e depois do ensaio, em `resultados_concorrencia_qdrant_<métrica>_<sufixo>_segmentos.txt`.

**Cliente e servidor em núcleos separados (Tabela 4.31).** Para saber quanto de cada patamar se deve à partilha da máquina com o cliente, os níveis de 8, 16 e 32 processos foram repetidos com os contentores nos núcleos 2 e 3 e o cliente nos núcleos 0 e 1. No fim, devolve os 4 núcleos aos contentores:

```bash
docker update --cpuset-cpus 2,3 qdrant pgvector chromadb
taskset -c 0,1 python3 scripts/escalabilidade_qdrant.py --metric l2 --niveis 8 16 32 --sufixo _isolado
docker update --cpuset-cpus 0-3 qdrant pgvector chromadb
```

**Segmentos do Qdrant.** O número de segmentos de uma coleção do Qdrant não é fixado pelos scripts e variou entre criações com os mesmos dados (3 ou 4 a um milhão de vetores). Com 3 segmentos, o *throughput* concorrente em L2 foi cerca de 20% mais alto do que com 4. Confirma-o antes de comparar execuções:

```bash
curl -s http://localhost:6333/collections/disk_test_l2 | grep -o '"segments_count":[0-9]*'
```

### Passo 5: Diagnósticos
Os scripts de diagnóstico sustentam afirmações específicas da tese:

```bash
python3 scripts/diagnostico_qdrant.py --metric l2                          # qdrant-client vs. HTTP direto vs. tempo no servidor (Tabela 4.9)
python3 scripts/diagnostico_pgvector_servidor.py --metric l2 --perfil omissao  # latência no cliente vs. tempo no servidor do pgvector (Tabela 4.10)
python3 scripts/diagnostico_pedido_vazio.py --motor chromadb --metric l2      # tempo no servidor estimado por um pedido vazio (Tabela 4.11)
python3 scripts/diagnostico_serializacao_pgvector.py                        # tamanho e tempo de preparação dos vetores enviados pelo pgvector
python3 scripts/diagnostico_concorrencia.py                                 # threads vs. processos, qdrant-client vs. HTTP (Tabela 4.26)
python3 scripts/diagnostico_concorrencia.py --keepalive                     # Qdrant: qdrant-client com e sem keep-alive vs. HTTP (Secção 4.1.8)
```

O `diagnostico_pgvector_servidor.py` mede cada consulta uma só vez em cada passagem, depois de um reinício e do mesmo aquecimento da latência detalhada: latência no cliente, sem mais nada; `EXPLAIN (ANALYZE, BUFFERS)` com `track_io_timing`; e latência no cliente com a duração de cada instrução registada pelo PostgreSQL. Substitui o `diagnostico_pgvector.py`, mantido para referência, que corria o `EXPLAIN ANALYZE` logo a seguir à mesma consulta, quando as páginas de que ela precisava já estavam nos `shared_buffers`, e media, por isso, outro estado de *cache* (Secção 4.1.2).

O `diagnostico_pedido_vazio.py` estima o tempo no servidor do ChromaDB, que não o devolve, pela diferença entre a latência de uma consulta e a de um pedido que não faz pesquisa (`/api/v2/heartbeat`), enviados alternadamente na mesma sessão. Executa-o também com `--motor qdrant` e `--motor pgvector`, em que o tempo no servidor é conhecido, para validar a estimativa.

### Passo 6: Análise de sensibilidade do pgvector (Secção 4.1.9)
Repete o *benchmark* de base do pgvector a um milhão de vetores com a memória dimensionada para os dados, no contentor `pgvector-tuned` (`--perfil afinado`, 10 réplicas). O perfil `controlo` volta a medir a configuração por omissão no mesmo período (10 réplicas), e os perfis `buffers` e `mwm` completam um desenho 2x2 em L2 (3 réplicas cada), que separa o efeito dos `shared_buffers` do efeito do `maintenance_work_mem`. Em todos os perfis, exceto o de omissão, o script confirma os parâmetros com `SHOW` e regista o aviso do pgvector quando o grafo HNSW deixa de caber no `maintenance_work_mem` (`results_pgvector_<métrica>_<perfil>_avisos.txt`).

```bash
docker compose -f docker/pgvector-tuned-compose.yml up -d
python3 scripts/benchmark_base_pgvector.py --metric l2 --perfil afinado    # shared_buffers 2 GB, maintenance_work_mem 2 GB
python3 scripts/benchmark_base_pgvector.py --metric l2 --perfil controlo   # configuração por omissão, medida de novo
python3 scripts/benchmark_base_pgvector.py --metric l2 --perfil buffers    # shared_buffers 2 GB, maintenance_work_mem 1 GB (só L2)
python3 scripts/benchmark_base_pgvector.py --metric l2 --perfil mwm        # shared_buffers 128 MB, maintenance_work_mem 2 GB (só L2)
python3 scripts/diagnostico_pgvector_servidor.py --metric l2 --perfil afinado --construir
python3 scripts/otimizacao_pgvector.py --metric l2 --perfil afinado --m 16 --ef-search 64 80 96 112 128 --replica 1
```

Executa o `afinado`, o `controlo` e o diagnóstico nas duas métricas. O último comando, executado três vezes por métrica (`--replica 1` a `3`; em Cosseno, `--ef-search 64 96 104 112`), procura o `ef_search` com que o pgvector chega ao Recall@10 do Qdrant, no protocolo da otimização paramétrica (Tabela 4.35).

### Passo 7: Análise estatística e figuras
Depois de gerados os CSV, executa a análise estatística sobre os resultados do *benchmark* de base. Calcula as medianas das réplicas e compara os motores com o teste U de Mann-Whitney exato, com correção de Holm para comparações múltiplas, o delta de Cliff e o estimador de Hodges-Lehmann. Os outros scripts de análise aplicam os mesmos testes, ou resumem as réplicas, nos ensaios complementares:

```bash
python3 scripts/analise_estatistica.py results/benchmark_base       # Tabelas 4.1, 4.2, 4.5 e 4.6
python3 scripts/analise_protocolo_lote.py results/benchmark_base    # Tabela 4.3
python3 scripts/analise_qdrant_http.py results/benchmark_base       # Qdrant por pedidos HTTP diretos (Tabelas 4.1 e 4.2)
python3 scripts/analise_qdrant_segmentos.py results/benchmark_base  # Qdrant com um único segmento com dados (Tabela 4.4)
python3 scripts/analise_replicas.py results                         # réplicas da RAM, da otimização e do disco (Tabelas 4.14, 4.17 e 4.25)
python3 scripts/analise_pgvector_afinado.py results/pgvector_sensitivity          # Secção 4.1.9 (Tabela 4.32)
python3 scripts/analise_pgvector_2x2.py results/pgvector_sensitivity --metric l2   # Tabela 4.33
python3 scripts/analise_otimizacao_pgvector_afinado.py --metric L2 --pasta results/pgvector_sensitivity   # Tabela 4.35 (também --metric Cosine)
python3 scripts/gerar_figuras.py --dados results --saida figures
```

O `gerar_figuras.py` escreve o código LaTeX (pgfplots) das dez figuras do Capítulo 4, incluídas na tese com `\input{figuras/<nome>.tex}` (neste repositório, estão em `figures/`).

As Figuras 2.1 (pesquisa exata vs. aproximada) e 2.3 (distância euclidiana e similaridade de cosseno) são desenhadas com o Matplotlib e guardadas em `images/`:

```bash
python3 scripts/gerar_figura_pesquisa.py
python3 scripts/gerar_figura_metricas.py
```

## Limitações e avisos

### Limitações dos resultados
Estas limitações são discutidas na Secção 5.6 da tese, e definem as condições em que os resultados acima são válidos.

* **Âmbito da avaliação:** vetores de 128 dimensões (SIFT1M), até um milhão de vetores, um único servidor e cargas só de leitura. Os *embeddings* dos modelos de linguagem atuais têm entre 768 e 1 536 dimensões, onde o tamanho do índice, o custo das distâncias e o efeito da compressão mudam. Não foram avaliadas instalações distribuídas nem cargas mistas de leitura e escrita.
* **pgvector com a configuração por omissão do PostgreSQL:** os `shared_buffers` são de 128 MB, por isso a tabela (558 MiB) e o índice HNSW (782 MiB) a um milhão de vetores não cabem na *cache* do PostgreSQL. Com a memória dimensionada para os dados, a latência do pgvector desceu 65% e o tempo de construção do índice para cerca de metade, à custa de cerca de 2 GB de memória reservada, mas isto só foi avaliado no *benchmark* de base a um milhão de vetores (Secção 4.1.9). Os resultados da concorrência, do arranque a frio, do perfil de RAM, do disco e da inserção em lote valem só para a configuração por omissão, e a análise não cobre escalas em que os dados deixem de caber em memória.
* **A latência inclui o cliente:** as latências são medidas no cliente Python e incluem a biblioteca cliente de cada motor e o transporte. O cliente de *benchmark* corre no mesmo servidor e partilha os 4 núcleos com os motores; sob concorrência, o cliente do Qdrant ocupa cerca de 40% da máquina, pelo que o seu patamar subestima a capacidade do servidor. Com o cliente e os servidores em núcleos separados, a ordenação dos motores não mudou, mas o cliente do Qdrant ficou perto do limite dos seus dois núcleos, pelo que também esse valor é um limite inferior da capacidade do servidor (Secção 4.1.8). O tempo no servidor foi medido no Qdrant e no pgvector e, no ChromaDB, apenas estimado por um pedido vazio, um método que excede o tempo medido no servidor do Qdrant e do pgvector em 0,23 a 0,34 ms (Secção 4.1.2).
* **As bibliotecas cliente contam:** o `qdrant-client` 1.9.2 apresentou um nível de latência mais lento numa parte das consultas e limitou o *throughput* sob concorrência a pouco mais de metade do que o mesmo servidor atinge com pedidos HTTP diretos. Por isso, nos ensaios de concorrência, o Qdrant foi consultado por pedidos HTTP diretos, e o ChromaDB foi medido das duas formas. O nível mais lento deve-se à configuração por omissão do `qdrant-client`, que desliga o *keep-alive* quando o servidor é `localhost` ou `127.0.0.1`, pelo que cada consulta abre uma ligação TCP nova. Criar o cliente com `limits=httpx.Limits(max_keepalive_connections=20)` elimina-o e deixa a latência a menos de 0,1 ms da dos pedidos HTTP diretos (Secção 4.1.2; [*issue* #1696 do qdrant-client](https://github.com/qdrant/qdrant-client/issues/1696)). Os ensaios de concorrência não foram repetidos com esta opção.
* **A memória só conta a *page cache* em parte:** os valores de RAM vêm do `docker stats` e das estatísticas do *cgroup*, que contam a *cache* de ficheiros do sistema operativo só em parte e de forma dependente da história da máquina: no diagnóstico do pgvector, as páginas continuaram em memória depois de um reinício do contentor, mas deixaram de ser contadas (Secção 4.1.9). Isto favorece o pgvector com a configuração por omissão, que serve as consultas a partir dessa *cache*, e impede comparar os totais de memória das suas duas configurações.
* **Poucas réplicas em alguns ensaios:** cada configuração da otimização paramétrica foi medida uma vez, e só os valores de `m` selecionados foram replicados três vezes. O perfil de RAM e o disco têm uma execução representativa e três réplicas adicionais. As diferenças pequenas nestes ensaios, como escolhas da otimização separadas por 0,01 a 0,05 pontos percentuais de *recall*, devem ser lidas como indicativas.
* **Segmentos das coleções do Qdrant:** o número de segmentos variou entre criações com os mesmos dados e parâmetros (3 ou 4 a um milhão de vetores) e altera o *throughput* concorrente em cerca de 20%; não foi registado na campanha principal. Os valores da concorrência foram reproduzidos com uma coleção de 4 segmentos.
* **O Recall@10 do Qdrant depende do número de grafos:** na configuração por omissão, cada segmento tem o seu grafo HNSW e a consulta percorre-os todos, pelo que, com os mesmos `m`, `ef_construction` e `ef_search`, o Qdrant faz mais trabalho de pesquisa do que o pgvector e o ChromaDB, que têm um único grafo. Com a coleção num único segmento com dados, o Recall@10 desceu de 98,83% para 96,99% em L2 (de 98,82% para 96,98% em Cosseno), abaixo do pgvector, e a latência p50 de 2,02 ms para 1,87 ms (Tabela 4.4). As conclusões da comparação com o mesmo Recall@10 (Tabela 4.18) mantêm-se.
* **Versões dos motores:** o Qdrant 1.9.4 (de 2024) é mais antigo do que as versões avaliadas do pgvector (0.8.1) e do ChromaDB (1.5.5). Versões posteriores do Qdrant e do seu cliente podem ter um desempenho diferente. Num diagnóstico exploratório (L2, um milhão de vetores, 5 réplicas, só latência), a mediana com o Qdrant 1.20.1 foi de cerca de 2,13 ms pelo `qdrant-client` 1.20.0 e de 1,50 ms por pedidos HTTP diretos, contra 2,01 ms e 1,75 ms com o 1.9.4 ([*issue* #1696 do qdrant-client](https://github.com/qdrant/qdrant-client/issues/1696)).
* **Duas campanhas:** os ensaios foram feitos em duas campanhas. Só a final (com o modo `performance` do processador e os protocolos corrigidos) está na tese e neste repositório. A única exceção é o registo de uma execução anterior da otimização do Qdrant, em `results/optimization/leitura_8gib/`, que a tese discute na Secção 4.1.4.

### Avisos para quem for reproduzir os ensaios
Problemas encontrados ao longo dos ensaios, que afetam quem os repetir:

* **O ChromaDB não apaga os ficheiros do índice das coleções removidas.** Acumulam-se no volume (chegaram a várias dezenas de gigabytes durante a tese) e alteram as medições de disco e de memória. Os scripts que criam coleções esvaziam o volume no início (ver *Como executar os ensaios*).
* **O ChromaDB tem de ser reiniciado entre réplicas.** Sem reinício, a memória das coleções removidas não é libertada, e o valor em repouso vai subindo.
* **O Qdrant só indexa segmentos maiores do que o `indexing_threshold`** (20 000 KB por omissão, cerca de 40 000 vetores por segmento). Sem o alterar, as coleções até 100 000 vetores são pesquisadas de forma exaustiva, sem HNSW. Os scripts baixam o limiar para o índice ser sempre construído.
* **O Qdrant carrega todas as coleções no arranque.** No ensaio de arranque a frio, mantém só a coleção que estás a medir.
* **O número de segmentos do Qdrant não é fixo.** Resulta da forma como o otimizador funde os segmentos durante a indexação e variou entre criações da mesma coleção (3 ou 4 a um milhão de vetores), com cerca de 20% de diferença no *throughput* concorrente. Regista o `segments_count` antes de comparar execuções (ver o Passo 4).
* **O pgvector precisa da classe de operadores da métrica** (`vector_l2_ops` ou `vector_cosine_ops`); caso contrário, o PostgreSQL ignora o índice HNSW e faz uma pesquisa sequencial. Os scripts confirmam o plano da consulta antes de medir.
* **No pgvector, os identificadores têm de começar em 0,** como nos ficheiros do *ground truth*. Corre o `disco_pgvector.py` depois dos scripts do perfil de RAM, que criam tabelas com identificadores a começar em 1.
* **No pgvector, a preparação dos vetores no cliente conta:** os vetores normalizados (Cosseno) geram um texto 3,6 vezes maior do que os valores inteiros do SIFT (L2), o que explica a maior parte da ingestão mais lenta em Cosseno (Secção 4.1.5).
* **Usa o modo `performance` do processador.** O *throughput* do ChromaDB com lotes de 100 vetores foi cerca de 40% mais alto com o `performance` do que com o `powersave` (1 734 contra 1 240 vec/s), a maior diferença observada entre os dois modos.
* **O tempo de arranque tem uma resolução de cerca de 0,1 s,** porque os scripts verificam a cada 0,1 s se o motor está pronto. Pela mesma razão, o tempo de índice de 0,41 s do Qdrant com 100 e 1 000 vetores não mede a construção do índice.
* **O nome dos volumes depende da pasta onde estão os ficheiros do Compose** (`<pasta>_<volume>`). Confirma-o com `docker volume ls` se os ficheiros do Compose estiverem noutra pasta que não `docker/`.

## Estrutura do repositório

* `docker/`: os ficheiros Docker Compose, que garantem a paridade de *hardware* (4 CPUs, 8 GiB de RAM), incluindo o `pgvector-tuned-compose.yml`, usado só na análise de sensibilidade do pgvector.
* `scripts/`: todos os scripts Python (preparação do dataset, inserção, *benchmarking*, monitorização, diagnósticos, análise e figuras).
* `results/`: os CSV finais, numa pasta por ensaio (`benchmark_base`, `latency`, `ram_profiling`, `optimization`, `batch_insertion`, `cold_warm`, `disk`, `concurrency`, `pgvector_sensitivity`). O ficheiro [`results/README.pt.md`](results/README.pt.md) explica cada coluna e a tabela ou figura da tese em que cada ficheiro é usado.
* `figures/`: o código LaTeX das figuras do Capítulo 4, gerado a partir de `results/`.
* `docs/`: as notas sobre a preparação do dataset e o diagrama da arquitetura.

## Citação
Se usares os dados ou a metodologia deste *benchmark*, cita a tese original:
> Caneira, F. D. M. M. (2026). *Análise Comparativa de SGBDV: Benchmark Experimental entre Qdrant, pgvector e ChromaDB.* Dissertação de Mestrado, Universidade Politécnica de Santarém.
