"Gera o arquivo TOML restrito a este projeto, sem alterar o perfil do usuário."
from pathlib import Path
import json


def configuracao(raiz):
    script = json.dumps(str(raiz / "mcp" / "ipv4.py"), ensure_ascii=False)
    return f'''# Gerado localmente. O caminho absoluto fica fora do versionamento.
[agents]
max_concurrent_threads_per_session = 2

[mcp_servers.redes_lab]
command = "python3"
args = ["-I", "-B", "-S", {script}]
enabled_tools = ["calcular_subrede"]
startup_timeout_sec = 10
tool_timeout_sec = 10
'''


if __name__ == "__main__":
    raiz = Path(__file__).resolve().parents[1]
    pasta = raiz / ".codex"
    destino = pasta / "config.toml"
    if not (raiz / "mcp" / "ipv4.py").is_file() or pasta.is_symlink() or destino.is_symlink():
        raise SystemExit("Confira o servidor e os caminhos locais antes de continuar.")
    pasta.mkdir(exist_ok=True)
    texto = configuracao(raiz)
    if destino.exists():
        if destino.read_text(encoding="utf-8") != texto:
            raise SystemExit("Já existe uma configuração diferente. Arquivo preservado.")
        print("Configuração já presente.")
    else:
        with destino.open("x", encoding="utf-8") as arquivo:
            arquivo.write(texto)
        print("Configuração local criada.")
