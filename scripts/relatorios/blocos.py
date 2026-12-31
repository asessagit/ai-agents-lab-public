"""Subconjunto de Markdown do laboratório. Nenhum HTML fornecido é executado."""
from dataclasses import dataclass
from html import escape
import re
import textwrap
import unicodedata

LIMITE_TEXTO = 200_000
LIMITE_CELULA = 600


@dataclass(frozen=True)
class Bloco:
    tipo: str
    texto: str = ""
    linhas: tuple = ()


def normalizar(texto):
    # Conte antes de NFC. A composição de acentos pode encurtar uma
    # entrada truncada durante a leitura limitada da entrada padrão.
    if len(texto) > LIMITE_TEXTO:
        raise ValueError("A entrada ultrapassa 200 mil caracteres.")
    texto = unicodedata.normalize("NFC", texto.replace("\r\n", "\n").replace("\r", "\n"))
    if (not texto.strip() or len(texto) > LIMITE_TEXTO or
            re.search(r"[\x00-\x08\x0b-\x1f\ud800-\udfff\ufffe\uffff]", texto)):
        raise ValueError("Use texto UTF-8 não vazio de até 200 mil caracteres, sem controles.")
    sinais = (r"(?i)\b(?:authorization|password|senha|access_token|api[_-]?key|token)\s*['\"]?\s*[:=]\s*\S"
              r"|-----BEGIN [^-]*PRIVATE KEY-----|\b(?:gh[pousr]_|github_pat_|sk-)[a-z0-9_-]{12,}"
              r"|\bbearer\s+\S{8,}|https?://\S*(?:login/device|deviceauth|oauth/authorize)")
    if re.search(sinais, texto):
        raise ValueError("Possível credencial ou link de acesso. Revise a entrada antes de salvar.")
    texto = texto.strip()
    return texto + "\n" if len(texto) < LIMITE_TEXTO else texto


def celulas(linha):
    return tuple(c.strip() for c in linha.strip()[1:-1].split("|"))


def analisar(md):
    """Uma linha de prosa por parágrafo. Blocos cercados e tabelas são explícitos."""
    linhas = md.splitlines()
    i = 0
    partes = []
    while i < len(linhas):
        s = linhas[i].strip()
        i += 1
        if not s:
            continue
        if s.startswith(("```", "~~~")):
            inicio = i
            while i < len(linhas) and linhas[i].strip() != s[:3]:
                i += 1
            if i == len(linhas):
                raise ValueError(f"Feche o bloco iniciado na linha {inicio}.")
            partes.append(Bloco("codigo", "\n".join(linhas[inicio:i]).expandtabs(4)))
            i += 1
        elif s.startswith("|") and s.endswith("|"):
            rows = [celulas(s)]
            col = len(rows[0])
            if max(map(len, rows[0])) > LIMITE_CELULA:
                raise ValueError(f"Cabeçalho com célula longa demais na linha {i}.")
            if not (1 <= col <= 8) or i >= len(linhas) or not re.fullmatch(
                    r"\s*\|(?:\s*:?-{3,}:?\s*\|){" + str(col) + r"}\s*", linhas[i]):
                raise ValueError(f"Tabela inválida na linha {i}. Use até 8 colunas e o separador |---|.")
            i += 1
            while i < len(linhas) and linhas[i].strip().startswith("|"):
                row = celulas(linhas[i])
                if (len(row) != col or not linhas[i].strip().endswith("|") or
                        max(map(len, row)) > LIMITE_CELULA):
                    raise ValueError(f"Células inválidas ou longas demais na linha {i + 1}.")
                rows.append(row)
                i += 1
            partes.append(Bloco("tabela", linhas=tuple(rows)))
        else:
            m = re.match(r"^(#{1,3}|>)\s+(.+)$", s)
            if m:
                tipo = {"#": "h1", "##": "h2", "###": "h3", ">": "nota"}[m[1]]
                s = m[2]
            else:
                tipo = "p"
            if tipo.startswith("h") and len(s) > 160:
                raise ValueError("Limite cada título a 160 caracteres.")
            partes.append(Bloco(tipo, s))
    if not partes or partes[0].tipo != "h1":
        raise ValueError("Inicie o relatório com # seguido de espaço e título.")
    return partes


def larguras(linhas):
    """Repartir a largura sem deixar uma coluna de prosa dominar a tabela."""
    pesos = [min(44, max(5, max(map(len, col)))) for col in zip(*linhas)]
    return [0.24 / len(pesos) + 0.76 * v / sum(pesos) for v in pesos]


def quebrar_codigo(texto, limite=88):
    return [linha for s in texto.split("\n")
            for linha in (textwrap.wrap(s, limite, break_on_hyphens=False,
                                         replace_whitespace=False, drop_whitespace=False) or [""])]


def html(blocos, carimbo):
    # Cada elemento de dados é escapado. Sem scripts ou recursos de rede.
    corpo = []
    for b in blocos:
        if b.tipo == "tabela":
            rows = []
            for i, row in enumerate(b.linhas):
                tag = "th" if not i else "td"
                cells = "".join(f"<{tag}>{escape(s)}</{tag}>" for s in row)
                rows.append("<tr>" + cells + "</tr>")
            corpo.append('<div class="rolar"><table><thead>' + rows[0] + "</thead><tbody>"
                         + "".join(rows[1:]) + "</tbody></table></div>")
        else:
            tag = {"nota": "blockquote", "codigo": "pre"}.get(b.tipo, b.tipo)
            corpo.append(f"<{tag}>{escape(b.texto)}</{tag}>")
    return """<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline'">
<title>""" + escape(blocos[0].texto) + """</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#edf3f6;color:#153049;
font:16px/1.55 system-ui,sans-serif}main{max-width:1020px;margin:2em auto;padding:4%;
border-top:6px solid #007066;background:white}header{color:#00675f;font-weight:700;
font-size:.84em}h1,h2,h3{line-height:1.23;break-after:avoid;overflow-wrap:anywhere}
h1{margin-top:1em}h2,h3{color:#00675f;margin-top:1.6em}h2{font-size:1.25em}
p,blockquote,pre{overflow-wrap:anywhere}.rolar{overflow:auto}
table{border-collapse:collapse;width:100%;font-size:.92em;font-variant-numeric:tabular-nums}
th,td{text-align:left;vertical-align:top;padding:.55em .75em}
th,pre{background:#123049;color:white}tr:nth-child(odd){background:#eef4f8}
blockquote,pre{margin:1em 0;padding:1em}blockquote{border-left:4px solid #007066;background:#e5f6f1}
pre{white-space:pre-wrap;font: .89em/1.4 ui-monospace,monospace}tr{break-inside:avoid}
@page{size:A4;margin:16mm}@media print{main{padding:0;margin:0}body{font-size:10pt}
.rolar,blockquote,pre{break-inside:avoid}p{orphans:2;widows:2}
.rolar{overflow:visible}td,th{overflow-wrap:anywhere;padding:.38em}pre,th{color:#153049;background:#edf3f6}}
</style></head><body><main><header>""" + escape(carimbo) + "</header>\n" + "\n".join(corpo) + "</main></body></html>\n"
