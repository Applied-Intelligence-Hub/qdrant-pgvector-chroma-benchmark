"""
Esvazia o volume de dados do ChromaDB.

O servidor do ChromaDB não remove do disco os ficheiros do índice das coleções
apagadas. Esses ficheiros acumulam-se entre ensaios e alteram as medições de
disco e de memória. Os scripts que criam coleções chamam esvaziar_volume() no
início, para cada série de ensaios partir de um volume vazio.

ATENÇÃO: apaga todas as coleções da instância, incluindo as disk_test_<metrica>.

Uso direto: python scripts/volume_chromadb.py
"""
import subprocess
import time

import requests

CONTAINER = "chromadb"
DATA_DIR = "/data"
HEARTBEAT = "http://localhost:8000/api/v2/heartbeat"
MOUNT = ('{{range .Mounts}}{{if eq .Destination "' + DATA_DIR + '"}}'
         '{{if .Name}}{{.Name}}{{else}}{{.Source}}{{end}}{{end}}{{end}}')


def _docker(*args):
    return subprocess.run(["docker", *args], capture_output=True, text=True, check=True).stdout.strip()


def tamanho_mb():
    return int(_docker("exec", CONTAINER, "du", "-sb", DATA_DIR).split()[0]) / (1024 * 1024)


def esperar_pronto(timeout_s=120):
    limite = time.time() + timeout_s
    while time.time() < limite:
        try:
            if requests.get(HEARTBEAT, timeout=2).status_code == 200:
                return
        except requests.RequestException:
            pass
        time.sleep(1)
    raise TimeoutError("O ChromaDB não respondeu depois de esvaziar o volume.")


def esvaziar_volume():
    """Pára o contentor, apaga tudo o que está no volume e volta a arrancá-lo."""
    volume = _docker("inspect", "-f", MOUNT, CONTAINER)
    if not volume:
        raise SystemExit(f"O contentor '{CONTAINER}' não tem nenhum volume montado em {DATA_DIR}.")
    _docker("start", CONTAINER)
    esperar_pronto()
    antes = tamanho_mb()
    _docker("stop", CONTAINER)
    _docker("run", "--rm", "-v", f"{volume}:/volume", "busybox",
            "find", "/volume", "-mindepth", "1", "-delete")
    _docker("start", CONTAINER)
    esperar_pronto()
    print(f"Volume do ChromaDB esvaziado ({volume}): {antes:.1f} MiB -> {tamanho_mb():.1f} MiB", flush=True)


if __name__ == "__main__":
    esvaziar_volume()
