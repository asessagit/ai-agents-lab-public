"""Gerar, auditar e consultar resultados locais do AI Agents Lab."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

# O modo -I exclui a pasta do script. Inclua apenas os módulos desta cópia.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from relatorios.arquivo import conferir, entrada, listar, salvar
from relatorios.auditoria import auditar, dados_lab03
from relatorios.eventos import Eventos, importar


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    acoes = parser.add_subparsers(dest="acao", required=True)
    g = acoes.add_parser("gerar", help="converter Markdown em quatro formatos")
    g.add_argument("fonte", help="arquivo .md em resultados/ ou labs/, ou - para stdin")
    a = acoes.add_parser("auditar", help="comparar plano e novas consultas MCP locais")
    a.add_argument("fonte", help="plano JSON, - para JSON em stdin ou Markdown do Lab 03")
    a.add_argument("--registrar", action="store_true", help="salvar relatório, eventos e manifesto")
    acoes.add_parser("capturar", help="guardar apenas metadados permitidos de codex exec --json via stdin")
    acoes.add_parser("historico", help="listar registros locais em ordem decrescente")
    acoes.add_parser("conferir", help="conferir tamanhos e SHA-256").add_argument("id")
    args = parser.parse_args()
    if args.acao == "historico":
        listar()
        return 0
    if args.acao == "conferir":
        conferir(args.id)
        return 0

    eventos = Eventos()
    log = eventos.adicionar
    log("operacao.inicio", acao=args.acao)
    if args.acao == "capturar":
        estado = importar(sys.stdin, log)
        conferir(salvar("captura", estado, eventos))
        return 0 if estado == "CONCLUIDO" else 1
    if args.acao == "gerar":
        md = entrada(args.fonte, {".md"})
        log("fonte.markdown", origem="stdin" if args.fonte == "-" else "arquivo")
        conferir(salvar("relatorio", "GERADO", eventos, md))
        return 0

    texto = entrada(args.fonte, {".md", ".json"})
    if args.fonte.endswith(".md"):
        plano, erros, balanco = dados_lab03(texto)
        log("fonte.lab03", formato="markdown")
    else:
        plano, erros, balanco = json.loads(texto), [], None
        log("fonte.plano", formato="json")
    md, estado = auditar(plano, log, erros, balanco)
    print(md)
    if args.registrar:
        conferir(salvar("auditoria", estado, eventos, md))
    return 0 if estado == "APROVADO" else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (json.JSONDecodeError, KeyError, IndexError, AttributeError, TypeError, RecursionError):
        print("Entrada ou resposta MCP incompleta. Confira os campos, as tabelas e a sintaxe JSON.", file=sys.stderr)
        sys.exit(2)
    except (ValueError, OSError, subprocess.SubprocessError) as erro:
        print(f"Operação interrompida. {erro}", file=sys.stderr)
        sys.exit(2)
