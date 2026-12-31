"""Valida IPv4 com aritmética inteira, depois confronta os retornos MCP reais."""
from ipaddress import IPv4Address
import json
from pathlib import Path
import subprocess
import sys

from .blocos import analisar

RAIZ = Path(__file__).resolve().parents[2]


def exigir(condicao, mensagem):
    if not condicao:
        raise ValueError(mensagem)


def decompor(cidr):
    exigir(isinstance(cidr, str) and cidr.count("/") == 1, "Informe IPv4/prefixo.")
    endereco, p = cidr.split("/")
    exigir(p.isascii() and p.isdecimal() and 0 <= int(p) <= 32 and str(int(p)) == p,
           "O prefixo deve ir de 0 a 32.")
    ip = int(IPv4Address(endereco))
    tamanho = 1 << (32 - int(p))
    inicio = ip // tamanho * tamanho
    return ip, inicio, inicio + tamanho - 1, tamanho


def addr(n):
    return str(IPv4Address(n))


def calcular(cidr):
    ip, inicio, fim, tamanho = decompor(cidr)
    reserva = int(tamanho > 2)
    return dict(entrada=cidr, rede=addr(inicio) + "/" + cidr.split("/")[1],
                mascara=addr(2**32 - tamanho), broadcast=addr(fim) if reserva else None,
                primeiro=addr(inicio + reserva), ultimo=addr(fim - reserva),
                total=tamanho, utilizaveis=tamanho - 2 * reserva,
                entrada_na_faixa_util=inicio + reserva <= ip <= fim - reserva,
                tipo={1: "rota para um endereço", 2: "ponto a ponto (RFC 3021)"}.get(
                    tamanho, "sub-rede convencional"))


def mcp(cidrs, registrar):
    """Uma sessão, com inicialização, descoberta e uma chamada por argumento."""
    def req(i, metodo, **params):
        return dict(jsonrpc="2.0", id=i, method=metodo, params=params)

    versao_lab = (RAIZ / "VERSION").read_text(encoding="utf-8").strip()
    pedidos = [req(1, "initialize", protocolVersion="2025-11-25", capabilities={},
                   clientInfo={"name": "auditoria-local", "version": versao_lab}),
               {"jsonrpc": "2.0", "method": "notifications/initialized"},
               req(2, "tools/list")]
    pedidos.extend(req(i, "tools/call", name="calcular_subrede", arguments={"cidr": cidr})
                   for i, cidr in enumerate(cidrs, 3))
    registrar("mcp.inicio", servidor="redes_lab", transporte="stdio", consultas=len(cidrs))
    processo = subprocess.run([sys.executable, "-I", "-B", "-S", "mcp/ipv4.py"], cwd=RAIZ,
                              input="".join(json.dumps(r) + "\n" for r in pedidos),
                              capture_output=True, encoding="utf-8", timeout=20, check=True)
    mensagens = [json.loads(linha) for linha in processo.stdout.splitlines()]
    exigir(len(mensagens) == len(cidrs) + 2, "MCP devolveu uma quantidade inesperada de mensagens.")
    for i, msg in enumerate(mensagens, 1):
        exigir(msg.get("id") == i and msg.get("jsonrpc") == "2.0" and
               "error" not in msg and "result" in msg, f"Falha no protocolo MCP na resposta {i}.")
    info = mensagens[0]["result"]["serverInfo"]
    exigir(info["name"] == "redes_lab" and
           "calcular_subrede" in [t["name"] for t in mensagens[1]["result"]["tools"]],
           "Servidor ou ferramenta de sub-rede indisponível.")
    for i, cidr in enumerate(cidrs, 3):
        item = mensagens[i-1]["result"]
        exigir(item["isError"] is False and item["content"][0]["type"] == "text",
               f"A ferramenta falhou para {cidr}.")
        dados = json.loads(item["content"][0]["text"])
        esperado = calcular(cidr)
        exigir(dados == esperado and all(type(dados[k]) is type(v) for k, v in esperado.items()),
               f"Divergência entre cálculo local e servidor MCP para {cidr}.")
        registrar("mcp.resposta", id=i, ferramenta="calcular_subrede", argumentos={"cidr": cidr},
                  isError=item["isError"], resultado=dados)
    registrar("mcp.fim", conferidas=len(cidrs))


def validar(entrada):
    exigir(isinstance(entrada, dict) and set(entrada) <= {"titulo", "bloco", "segmentos", "compacto"},
           "Confira o objeto do plano e os campos aceitos no guia.")
    ip, base, fim, total = decompor(entrada["bloco"])
    exigir(ip == base, "O endereço do bloco principal precisa estar alinhado.")
    exigir(type(entrada.get("compacto", False)) is bool, "compacto deve ser booleano.")
    titulo = entrada["titulo"]
    exigir(isinstance(titulo, str) and 1 <= len(titulo.strip()) <= 115 and titulo.isprintable(),
           "Título obrigatório em uma linha de até 115 caracteres.")
    segmentos = entrada["segmentos"]
    exigir(isinstance(segmentos, list) and 1 <= len(segmentos) <= 128, "Use de 1 a 128 segmentos.")
    vistos = set()
    for i, s in enumerate(segmentos, 1):
        exigir(isinstance(s, dict) and set(s) <= {"nome", "demanda", "cidr", "fase", "gateway", "extremo"},
               f"Confira os campos do segmento {i}.")
        nome = s["nome"]
        exigir(isinstance(nome, str) and nome.isprintable() and 1 <= len(nome) <= 50 and "|" not in nome
               and nome.strip() == nome and nome.casefold() not in vistos, f"Nome inválido ou repetido na linha {i}.")
        vistos.add(nome.casefold())
        exigir(type(s["demanda"]) is int and 0 < s["demanda"] <= 2**32, "Demanda inteira positiva obrigatória.")
        exigir(s.get("fase", "base") in ("base", "proposta", "expansao"), "Fase inválida.")
        decompor(s["cidr"])
        for k in ("gateway", "extremo"):
            if k in s:
                exigir(isinstance(s[k], str), "Informe um endereço IPv4 em texto.")
                IPv4Address(s[k])
    exigir(any(s.get("fase", "base") == "base" for s in segmentos), "Falta um segmento base.")
    return base, fim, total


def dados_lab03(md):
    """Lê as tabelas do modelo original. As demandas são as do enunciado publicado."""
    plano = json.loads((RAIZ / "labs/03-vlsm.json").read_text(encoding="utf8"))
    tabelas = [b.linhas for b in analisar(md) if b.tipo == "tabela"]
    erros = []
    if plano["bloco"] not in md:
        erros.append("O bloco principal do Lab 03 está ausente.")

    def tabela(cab, n):
        achados = [tb for tb in tabelas if tb[0] == tuple(cab.split("|"))]
        exigir(len(achados) == 1 and len(achados[0]) == n+1,
               f"Esperava {n} linhas na tabela {cab}. Use o formato do Lab 03 ou um plano JSON.")
        return achados[0][1:]

    consultas = tabela("Nº|Segmento|cidr|Máscara|Total|Úteis", 10)
    faixas = tabela("Nº|Primeiro host|Último host|Broadcast|Execução", 10)
    redes = tabela("Segmento|CIDR|h|Demanda|Úteis|Folga", 9)
    interfaces = tabela("Segmento|Gateway ou R1|Outro extremo", 9)
    balanco = tabela("Indicador|Antes|Depois|Variação", 7)
    j = 0
    for i, seg in enumerate(plano["segmentos"]):
        nome, cidr, dem = seg["nome"], consultas[i][2], seg["demanda"]
        c = calcular(cidr)
        num = f"{i+1:02d}"
        if cidr != seg["cidr"]:
            erros.append(f"{nome} diverge do primeiro bloco previsto no Lab 03.")
        seg["cidr"] = cidr
        if consultas[i] != (num, nome, cidr, c["mascara"], str(c["total"]), str(c["utilizaveis"])):
            erros.append(f"Consulta {num} com máscara, capacidade ou identificação divergente.")
        if faixas[i] != (num, c["primeiro"], c["ultimo"], c["broadcast"], "Sucesso"):
            erros.append(f"Consulta {num} com faixa, broadcast ou estado divergente.")
        if seg.get("fase") == "proposta":
            continue
        if redes[j] != (nome, cidr, str(c["total"].bit_length()-1), str(dem),
                        str(c["utilizaveis"]), str(c["utilizaveis"]-dem)):
            erros.append(f"Plano da seção 10 divergente em {nome}.")
        extremo = interfaces[j][2].split()
        esperado = [nome[-2:], c["ultimo"]] if "extremo" in seg else ["—"]
        if interfaces[j][:2] != (nome, c["primeiro"]) or extremo != esperado:
            erros.append(f"Confira as interfaces de {nome}.")
        j += 1
    return plano, erros, balanco


def primeiro_livre(inicio, tamanho, ocupados):
    # Saltar intervalos inteiros, inclusive quando o bloco pai é um /0.
    pos = (inicio+tamanho-1)//tamanho*tamanho
    for a, z, _ in sorted(ocupados):
        if pos+tamanho-1 < a:
            break
        if pos <= z:
            pos = (z+tamanho)//tamanho*tamanho
    return pos


def tabela_md(cab, rows):
    def linha(cols):
        return "| " + " | ".join(map(str, cols)) + " |"

    return "\n".join([linha(cab), linha(["---"] * len(cab)), *(linha(row) for row in rows)])


def saldo(rows, total):
    n = sum(c["total"] for s, c in rows)
    uteis = sum(c["utilizaveis"] for s, c in rows)
    demanda = sum(s["demanda"] for s, c in rows)
    return [n, total-n, uteis, demanda, uteis-demanda, n-uteis, n*100/total]


def percent(valor):
    return f"{valor:.6f}".rstrip("0").rstrip(".").replace(".", ",")


def auditar(plano, registrar, erros=None, balanco=None):
    base, fim, total = validar(plano)
    erros = list(erros or [])
    segmentos = plano["segmentos"]
    mcp([s["cidr"] for s in segmentos], registrar)
    ocupados, registros, candidatos, limites = [], [], [], []
    inicial, final = [], []
    fases = ("base", "proposta", "expansao")
    for s in sorted(segmentos, key=lambda seg: fases.index(seg.get("fase", "base"))):
        fase = s.get("fase", "base")
        nome, cidr, dem = s["nome"], s["cidr"], s["demanda"]
        c = calcular(cidr)
        ip, a, z, n = decompor(cidr)
        falhas = []
        if ip != a:
            falhas.append("fora do alinhamento")
        if not base <= a <= z <= fim:
            falhas.append("fora do bloco principal")
        if dem > c["utilizaveis"]:
            falhas.append("demanda maior que a capacidade")
        if "gateway" in s and s["gateway"] != c["primeiro"]:
            falhas.append("gateway ou R1 difere do primeiro host")
        if "extremo" in s and (s["extremo"] != c["ultimo"] or c["primeiro"] == c["ultimo"]):
            falhas.append("outro extremo inválido")
        if plano.get("compacto") and n > 4 and dem <= n//2-2:
            falhas.append("há um bloco convencional menor que atende à demanda")
        for ini, ult, outro in ocupados:
            x, y = max(ini, a), min(ult, z)
            if x <= y:
                falhas.append(f"interseção com {outro} de {addr(x)} até {addr(y)} ({y-x+1} endereços)")
        livre = primeiro_livre(base, n, ocupados)
        if fase == "proposta":
            sugestao = addr(livre) + "/" + cidr.split("/")[1] if livre+n-1 <= fim else "sem bloco livre"
            candidatos.append(f"{nome} ({cidr}) — " + (", ".join(falhas) or "sem conflito com a base")
                              + f". Primeiro espaço deste tamanho no plano inicial — {sugestao}.")
        else:
            if plano.get("compacto") and a != livre:
                falhas.append("alocação fora da primeira posição livre")
            erros.extend(f"{nome} — {f}." for f in falhas)
            ocupados.append((a, z, nome))
            final.append((s, c))
            if fase == "base":
                inicial.append((s, c))
        registros.append([nome, fase, cidr, dem, c["utilizaveis"], c["utilizaveis"]-dem])
        limites.append([nome, c["mascara"], c["primeiro"], c["ultimo"], c["broadcast"] or "—"])
    antes, depois = saldo(inicial, total), saldo(final, total)
    rotulos = ["Endereços alocados", "Endereços livres no /23" if total == 512 else "Endereços livres",
               "Capacidade útil alocada", "Demanda total", "Capacidade útil ociosa",
               "Reservas de rede e broadcast", "Ocupação do /23" if total == 512 else "Ocupação do bloco"]
    numeros = []
    for i, (nome, a, b) in enumerate(zip(rotulos, antes, depois)):
        delta = b-a
        sinal = "+" if delta > 0 else ""
        if i == 6:
            row = (nome, percent(a)+"%", percent(b)+"%", sinal+percent(delta)+" p.p.")
        else:
            row = (nome, str(a), str(b), sinal+str(delta))
        numeros.append(row)
        if balanco and tuple(x.replace("−", "-") for x in balanco[i]) != row:
            erros.append(f"Balanço divergente em {nome}.")
    estado = "REVISAR" if erros else "APROVADO"
    registrar("auditoria.conclusao", estado=estado, divergencias=len(erros), consultas=len(segmentos),
              descartadas=len(candidatos), segmentos_aceitos=len(final) if not erros else None)
    texto = [f"# Auditoria de redes IPv4 — {plano['titulo']}", f"> {estado} — {plano['bloco']}. "
             f"{len(segmentos)} respostas MCP conferidas com aritmética inteira.",
             "## Resultado do plano",
             *(erros or ["As faixas aceitas cabem no bloco e atendem às demandas, sem colisões."])]
    if candidatos:
        texto.extend(["## Propostas excluídas do saldo", *candidatos])
    texto.extend(["## Demanda e capacidade",
                  tabela_md(["Segmento", "Fase", "CIDR", "Demanda", "Úteis", "Folga"], registros),
                  "## Limites das redes",
                  tabela_md(["Segmento", "Máscara", "Primeiro", "Último", "Broadcast"], limites)])
    if not erros:
        texto.extend(["## Balanço de capacidade", tabela_md(["Indicador", "Antes", "Depois", "Variação"], numeros)])
    texto.extend(["## Alcance da auditoria",
                  "Esta execução consultou redes_lab.calcular_subrede localmente. "
                  "O cálculo verifica endereços IPv4. A disponibilidade dos dispositivos e a execução "
                  "de agentes em uma sessão anterior permanecem fora do teste."])
    return "\n\n".join(texto) + "\n", estado
