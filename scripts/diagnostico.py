"""Mostra dados básicos da máquina e do projeto. Sem rede ou acesso ao Docker Engine."""
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def ler(*cmd):
    if not shutil.which(cmd[0]):
        return "indisponível no PATH"
    try:
        p = subprocess.run(cmd, cwd=RAIZ, capture_output=True, text=True,
                           stdin=subprocess.DEVNULL, timeout=5, errors="replace")
    except (OSError, subprocess.TimeoutExpired):
        return "execução indisponível ou tempo esgotado"
    if p.returncode:
        return "sem confirmação"
    linhas = p.stdout.strip().splitlines()
    return linhas[0][:120] if linhas else "sem resposta"


def gib(n):
    return f"{n / (1 << 30):.1f} GiB".replace(".", ",")


print("Diagnóstico em modo de leitura")
print("Projeto  ", RAIZ.name)
print("Sistema  ", platform.system(), platform.release(), platform.machine())
print("Branch   ", ler("git", "--no-optional-locks", "branch", "--show-current"))
print("Python   ", sys.version.split()[0])
for nome, comando in [
    ("Git", ["git", "--version"]), ("GitHub CLI", ["gh", "--version"]),
    ("Node.js", ["node", "--version"]), ("npm", ["npm", "--version"]),
    ("Docker CLI", ["docker", "--version"])
]:
    print(f"{nome:11}", ler(*comando))
print("CPUs       ", len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count())
try:
    ram = next(linha for linha in Path("/proc/meminfo").read_text().splitlines()
               if linha.startswith("MemAvailable:"))
    print("RAM livre para uso ", gib(int(ram.split()[1]) * 1024))
except (OSError, StopIteration, ValueError, IndexError):
    print("Memória disponível sem medição.")
print("Espaço disponível no sistema de arquivos ", gib(shutil.disk_usage(RAIZ).free))
print("GitHub CLI e Docker CLI foram consultados apenas para obter versões.")
print("Autenticação do GitHub e acesso ao Docker Engine não foram testados.")
