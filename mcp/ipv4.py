"""Servidor MCP didático via stdio. A única ferramenta faz aritmética IPv4."""
import ipaddress
import json
import re
import sys

VERSOES = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
FERRAMENTA = {
    "name": "calcular_subrede",
    "description": ("Calcular rede, máscara, broadcast e faixa de hosts para um "
                    "IPv4 com prefixo CIDR. Cálculo local, sem consultar a rede."),
    "inputSchema": {
        "type": "object",
        "properties": {
            "cidr": {"type": "string", "maxLength": 18,
                     "description": "IPv4 e prefixo. Exemplo: 192.168.10.70/26"}
        },
        "required": ["cidr"], "additionalProperties": False
    },
    "annotations": {"readOnlyHint": True, "destructiveHint": False,
                    "idempotentHint": True, "openWorldHint": False}
}


def calcular(cidr):
    if not isinstance(cidr, str) or not re.fullmatch(
        r"(?:[0-9]{1,3}\.){3}[0-9]{1,3}/(?:[0-9]|[12][0-9]|3[0-2])", cidr
    ):
        raise ValueError("Use IPv4/prefixo, por exemplo 192.168.10.70/26.")
    try:
        interface = ipaddress.IPv4Interface(cidr)
    except ValueError as exc:
        raise ValueError("Confira se os quatro octetos vão de 0 a 255.") from exc
    rede = interface.network
    base, topo = rede.network_address, rede.broadcast_address
    p = rede.prefixlen
    if p == 32:
        primeiro, ultimo, tipo = base, base, "rota para um endereço"
    elif p == 31:
        primeiro, ultimo, tipo = base, topo, "ponto a ponto (RFC 3021)"
    else:
        primeiro, ultimo, tipo = base + 1, topo - 1, "sub-rede convencional"
    return {
        "entrada": cidr,
        "rede": rede.with_prefixlen,
        "mascara": str(rede.netmask),
        "broadcast": str(topo) if p < 31 else None,
        "primeiro": str(primeiro),
        "ultimo": str(ultimo),
        "total": rede.num_addresses,
        "utilizaveis": int(ultimo) - int(primeiro) + 1,
        "entrada_na_faixa_util": primeiro <= interface.ip <= ultimo,
        "tipo": tipo
    }


def erro(ident, codigo, mensagem):
    return {"jsonrpc": "2.0", "id": ident,
            "error": {"code": codigo, "message": mensagem}}


def atender(msg, sessao):
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
        return erro(None, -32600, "Requisição inválida.")
    metodo, ident = msg.get("method"), msg.get("id")
    if not isinstance(metodo, str):
        return None if "result" in msg or "error" in msg else erro(None, -32600, "Método inválido.")
    if "id" not in msg:
        if metodo == "notifications/initialized" and sessao.get("versao"):
            sessao["pronto"] = True
        return None
    if type(ident) not in (int, str):
        return erro(None, -32600, "Identificador inválido.")
    p = msg.get("params", {})
    if not isinstance(p, dict):
        return erro(ident, -32602, "Parâmetros inválidos.")
    if metodo == "initialize":
        v = p.get("protocolVersion")
        if not isinstance(v, str):
            return erro(ident, -32602, "Informe a versão do protocolo.")
        sessao.update(versao=v if v in VERSOES else VERSOES[0], pronto=False)
        resultado = {"protocolVersion": sessao["versao"],
                     "capabilities": {"tools": {"listChanged": False}},
                     "serverInfo": {"name": "redes_lab", "version": "1.0.0"}}
    elif metodo == "ping":
        resultado = {}
    elif not sessao.get("pronto"):
        return erro(ident, -32002, "Inicialize a sessão MCP.")
    elif metodo == "tools/list":
        resultado = {"tools": [FERRAMENTA]}
    elif metodo == "tools/call":
        if p.get("name") != FERRAMENTA["name"]:
            return erro(ident, -32602, "Ferramenta desconhecida.")
        args = p.get("arguments", {})
        if not isinstance(args, dict) or set(args) != {"cidr"}:
            return erro(ident, -32602, "Informe somente o argumento cidr.")
        try:
            texto = json.dumps(calcular(args["cidr"]), ensure_ascii=False)
            resultado = {"content": [{"type": "text", "text": texto}], "isError": False}
        except ValueError as exc:
            resultado = {"content": [{"type": "text", "text": str(exc)}], "isError": True}
    else:
        return erro(ident, -32601, "Método fora do escopo deste laboratório.")
    return {"jsonrpc": "2.0", "id": ident, "result": resultado}


def main():
    sessao = {}
    for linha in sys.stdin.buffer:
        try:
            resposta = atender(json.loads(linha), sessao)
        except (ValueError, RecursionError):
            resposta = erro(None, -32700, "JSON inválido.")
        if resposta is not None:
            print(json.dumps(resposta, ensure_ascii=True, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
