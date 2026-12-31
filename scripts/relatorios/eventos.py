"""Histórico mínimo em JSONL. Não registrar prompts ou saída livre do terminal."""
from datetime import datetime, timezone
import json
from ipaddress import IPv4Interface


def agora():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class Eventos:
    def __init__(self):
        self.registros = []

    def adicionar(self, evento, **campos):
        self.registros.append(dict(ordem=len(self.registros)+1, observado_utc=agora(),
                                   evento=evento, **campos))

    def jsonl(self):
        return "".join(json.dumps(v, ensure_ascii=False) + "\n" for v in self.registros)


TIPOS = {"thread.started", "turn.started", "turn.failed", "turn.completed",
         "item.started", "item.updated", "item.completed", "error"}
ITENS = {"command_execution", "file_change", "mcp_tool_call", "agent_message",
         "collab_tool_call", "reasoning", "web_search", "todo_list", "error"}
ESTADOS = {"completed", "failed", "in_progress", "cancelled", "declined", "errored"}


def importar(fluxo, gravar):
    """Consome codex exec --json via stdin sem persistir a sequência bruta."""
    ids = {}
    aberto = fim = falha = False
    contagem = 0
    for numero, linha in enumerate(fluxo, 1):
        if numero > 20000 or len(linha) > 4_000_000:
            raise ValueError("Fluxo acima do limite documentado.")
        registro = json.loads(linha)
        if not isinstance(registro, dict) or not isinstance(registro.get("type"), str):
            raise ValueError(f"Evento JSONL inválido na linha {numero}.")
        tipo = registro["type"]
        if tipo not in TIPOS:
            gravar("codex.desconhecido")
            continue
        dados = {}
        if tipo.startswith("item."):
            item = registro.get("item")
            if not isinstance(item, dict):
                raise ValueError(f"Item inválido na linha {numero}.")
            chave = item.get("id")
            if isinstance(chave, str):
                dados["item"] = ids.setdefault(chave, len(ids)+1)
            categoria = item.get("type")
            dados["categoria"] = categoria if categoria in ITENS else "outro"
            estado = item.get("status")
            if estado in ESTADOS:
                dados["estado"] = estado
                if estado in ("failed", "errored", "declined", "cancelled"):
                    falha = True
            if categoria == "collab_tool_call" and item.get("tool") in (
                    "spawn_agent", "wait", "close_agent", "send_input", "resume_agent"):
                dados["operacao"] = item["tool"]
            if categoria == "mcp_tool_call" and item.get("server") == "redes_lab" and (
                    item.get("tool") == "calcular_subrede"):
                dados["ferramenta"] = "redes_lab.calcular_subrede"
                args = item.get("arguments")
                cidr = args.get("cidr") if isinstance(args, dict) else None
                if isinstance(cidr, str) and len(cidr) <= 18:
                    try:
                        if str(IPv4Interface(cidr)) == cidr:
                            dados["cidr"] = cidr
                    except ValueError:
                        pass
        if tipo == "turn.started":
            if aberto:
                falha = True
            aberto, fim = True, False
        if tipo == "turn.completed":
            fim, aberto = aberto, False
        if tipo in ("turn.failed", "error") or dados.get("categoria") == "error":
            falha = True
        contagem += 1
        gravar("codex." + tipo, **dados)
    if not contagem:
        raise ValueError("Nenhum evento do Codex reconhecido.")
    return "COM_FALHAS" if falha else "CONCLUIDO" if fim and not aberto else "INCOMPLETO"
