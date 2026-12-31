"""Verificação local do AI Agents Lab 1.1.0. Execute no Ubuntu com Python 3.11+."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

RAIZ = Path(__file__).resolve().parents[1]
PYTHON = [sys.executable, "-I", "-B", "-S"]
VERSAO = "1.1.0"
VERSAO_MCP = "1.0.0"
TAG = "v" + VERSAO


def exigir(condicao, aviso):
    if not condicao:
        raise ValueError(aviso)


def requisicao(numero, metodo, **parametros):
    return {"jsonrpc": "2.0", "id": numero, "method": metodo, "params": parametros}


def consultar():
    ips = ("192.168.10.70/26", "192.168.10.127/26")
    mensagens = [
        requisicao(1, "initialize", protocolVersion="2025-11-25", capabilities={},
                   clientInfo={"name": "verificacao-local", "version": VERSAO}),
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        requisicao(2, "tools/list"),
    ]
    for numero, ip in enumerate(ips, 3):
        mensagens.append(requisicao(numero, "tools/call", name="calcular_subrede",
                                    arguments={"cidr": ip}))
    linhas = "".join(json.dumps(p) + "\n" for p in mensagens)
    retorno = subprocess.run(PYTHON + ["mcp/ipv4.py"], input=linhas, cwd=RAIZ,
                             timeout=12, text=True, capture_output=True, check=True)
    respostas = [json.loads(linha) for linha in retorno.stdout.splitlines()]
    exigir(len(respostas) == 4, "Quantidade inesperada de respostas MCP.")
    for n, mensagem in enumerate(respostas, 1):
        exigir(mensagem["jsonrpc"] == "2.0" and mensagem["id"] == n and
               "result" in mensagem and "error" not in mensagem,
               f"Resposta MCP inválida na etapa {n}.")
    info = respostas[0]["result"]["serverInfo"]
    exigir(info["name"] == "redes_lab" and info["version"] == VERSAO_MCP,
           "Confira a versão do servidor redes_lab.")
    nomes = [tool["name"] for tool in respostas[1]["result"]["tools"]]
    exigir(nomes == ["calcular_subrede"], "Confira a ferramenta do servidor.")
    campos = dict(rede="192.168.10.64/26", mascara="255.255.255.192",
                  broadcast="192.168.10.127", primeiro="192.168.10.65",
                  ultimo="192.168.10.126", total=64, utilizaveis=62,
                  tipo="sub-rede convencional")
    for ip, resposta, valido in zip(ips, respostas[2:], (True, False), strict=True):
        item = resposta["result"]
        exigir(item["isError"] is False, f"A chamada para {ip} falhou.")
        exigir(item["content"][0]["type"] == "text", "Tipo de conteúdo inesperado.")
        dados = json.loads(item["content"][0]["text"])
        exigir(dados["entrada"] == ip and dados["entrada_na_faixa_util"] is valido,
               f"Confira a classificação de {ip}.")
        for campo, valor in campos.items():
            exigir(dados[campo] == valor, f"Confira o campo {campo} de {ip}.")
        print(f"  {ip:<19} {'host utilizável' if valido else 'broadcast'}")
    print("MCP OK · redes_lab · calcular_subrede · 2 chamadas locais")


def git(*argumentos):
    return subprocess.run(["git", "--no-optional-locks", *argumentos], cwd=RAIZ,
                          check=True, text=True, capture_output=True, timeout=10).stdout.strip()


def conferir_git():
    exigir(git("rev-parse", "--is-shallow-repository") == "false",
           "Use um clone completo para conferir o histórico da edição pública.")
    exigir(git("rev-list", "--count", "HEAD") == "1",
           "A verificação com --git exige o commit inicial da edição pública.")
    exigir(git("show", "HEAD:VERSION") == VERSAO,
           "O commit inicial não contém a versão esperada.")

    exigir(not git("status", "--porcelain", "--untracked-files=no"),
           "Há alterações em arquivos rastreados pelo Git.")
    locais = {".codex/config.toml", "preparar_lab.py", "preparar_lab.py:Zone.Identifier"}
    rastreados = set(git("ls-files").splitlines())
    exigir(not locais.intersection(rastreados), "Arquivo local incluído no Git.")
    exigir(not any(p.startswith("resultados/") for p in rastreados), "Resultados locais no Git.")
    essenciais = {"LICENSE", "VERSION", "CHANGELOG.md", "README.md", "AGENTS.md", "docs/v1.1.0.md",
                  "mcp/ipv4.py", "labs/03-vlsm.json", "scripts/ativar.py", "scripts/diagnostico.py",
                  "scripts/verificar_versao.py", "scripts/lab.py", "tests/test_lab.py",
                  "tests/test_relatorios.py", ".agents/skills/gerar-relatorio/modelo.md"}
    essenciais.update(f".codex/agents/{n}.toml" for n in ("instrutor", "revisor", "auditor"))
    essenciais.update(f".agents/skills/{n}/SKILL.md"
                      for n in ("diagnostico-lab", "auditar-lab", "gerar-relatorio"))
    exigir(essenciais <= rastreados, "Falta um arquivo do laboratório no Git.")
    print(f"Git OK · {TAG} · commit {git('rev-parse', '--short=12', 'HEAD')}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--git", action="store_true", help="conferir a edição pública inicial no Git")
    args = parser.parse_args()
    exigir((RAIZ / "VERSION").read_text(encoding="utf-8").strip() == VERSAO,
           "O arquivo VERSION diverge da versão esperada.")
    print(f"AI Agents Lab {TAG} · testes locais", flush=True)
    subprocess.run(PYTHON + ["tests/test_lab.py"], cwd=RAIZ, check=True, timeout=60)
    subprocess.run(PYTHON + ["tests/test_relatorios.py"], cwd=RAIZ, check=True, timeout=90)
    consultar()
    if args.git:
        conferir_git()
    print("Verificação concluída com sucesso.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, IndexError, KeyError, TypeError, subprocess.SubprocessError) as erro:
        raise SystemExit(f"Verificação interrompida. {erro}") from None
