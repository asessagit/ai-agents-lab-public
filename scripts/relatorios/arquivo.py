"""Fontes locais indicadas pelo aluno e execuções em diretórios exclusivos."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
import json
import re
import secrets
import shutil
import sys
import tempfile

from .blocos import LIMITE_TEXTO, analisar, html, normalizar
from .impressao import pdf, imprimivel
from .word import docx

ROOT = Path(__file__).resolve().parents[2]
VERSAO = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
ID = re.compile(r"[0-9]{8}-[0-9]{6}Z-[a-f0-9]{12}")
ARQUIVOS = {"relatorio.md", "relatorio.html", "relatorio.pdf", "relatorio.docx"}
REGISTRO = {"eventos.jsonl"}


def entrada(caminho, extensoes):
    if caminho == "-":
        return normalizar(sys.stdin.read(LIMITE_TEXTO + 1))
    p = Path(caminho)
    if p.is_absolute() or not p.parts or p.parts[0] not in ("labs", "resultados") or ".." in p.parts:
        raise ValueError("Use um caminho relativo em labs/ ou resultados/.")
    if p.suffix not in extensoes:
        raise ValueError("Confira a extensão do arquivo de entrada.")
    arquivo = ROOT
    for parte in p.parts:
        arquivo /= parte
        if arquivo.is_symlink() or parte.startswith(".") or parte.lower() in (
                "auth.json", "credentials.json", "credenciais", "secrets", "token.json"):
            raise ValueError("Caminho de entrada não permitido.")
    if not arquivo.is_file() or arquivo.stat().st_size > 800000:
        raise ValueError("A entrada deve ser um arquivo local existente de até 800 KB.")
    return normalizar(arquivo.read_text(encoding="utf-8-sig"))


def historico(criar=False):
    pasta = ROOT
    for parte in ("resultados", "historico"):
        pasta /= parte
        if pasta.is_symlink() or (pasta.exists() and not pasta.is_dir()):
            raise ValueError("Não foi possível usar a pasta local de histórico com segurança.")
        if criar:
            pasta.mkdir(mode=0o700, exist_ok=True)
    return pasta


def renderizar(md, data):
    partes = analisar(md)
    carimbo = f"AI AGENTS LAB   /   {VERSAO}   /   {data} UTC"
    alertas = []
    if imprimivel(md) != md:
        alertas.append("O PDF adaptou símbolos para o alfabeto latino. O Markdown preserva o original.")
    return {"relatorio.md": md.encode(), "relatorio.html": html(partes, carimbo).encode(),
            "relatorio.docx": docx(partes, carimbo), "relatorio.pdf": pdf(partes, carimbo)}, alertas


def salvar(tipo, estado, eventos, md=None):
    momento = datetime.now(timezone.utc)
    ident = momento.strftime("%Y%m%d-%H%M%SZ-") + secrets.token_hex(6)
    if md is not None:
        md = normalizar(md)
        dados, avisos = renderizar(md, momento.strftime("%d/%m/%Y"))
    else:
        dados, avisos = {}, []
    eventos.adicionar("arquivo.preparado", operacao=tipo, estado=estado, versao=VERSAO)
    dados["eventos.jsonl"] = eventos.jsonl().encode()
    titulo = " ".join(md.splitlines()[0][2:].split()) if md else "Eventos do Codex"
    manifesto = {"id": ident, "utc": momento.isoformat(), "versao": VERSAO, "tipo": tipo,
                 "titulo": titulo,
                 "estado": estado, "avisos": avisos, "arquivos": {
                     nome: {"bytes": len(buf), "sha256": sha256(buf).hexdigest()}
                     for nome, buf in dados.items()}}
    validar_manifesto(manifesto, ident)
    dados["manifesto.json"] = (json.dumps(manifesto, ensure_ascii=False, indent=2)+"\n").encode()
    raiz = historico(True)
    temp = Path(tempfile.mkdtemp(prefix=".gerando-", dir=raiz))
    destino = raiz / ident
    try:
        for nome, buf in dados.items():
            with (temp/nome).open("xb") as arq:
                arq.write(buf)
        if destino.exists() or destino.is_symlink():
            raise ValueError("O identificador já existe. Os resultados foram preservados.")
        temp.rename(destino)
    except BaseException:
        shutil.rmtree(temp)
        raise
    print("ID", ident)
    for nome, buf in dados.items():
        print(f"{destino/nome}  ({len(buf)} bytes)")
    for aviso in avisos:
        print(aviso)
    return ident


def ler_manifesto(ident):
    if not ID.fullmatch(ident):
        raise ValueError("Use o ID exibido no histórico.")
    pasta = historico()/ident
    caminho = pasta/"manifesto.json"
    if pasta.is_symlink() or caminho.is_symlink() or not caminho.is_file() or caminho.stat().st_size > 16384:
        raise ValueError("Manifesto ausente ou inválido.")
    m = json.loads(caminho.read_text(encoding="utf-8"))
    validar_manifesto(m, ident)
    return m


def validar_manifesto(m, ident):
    """Aplicar as mesmas regras na gravação, na listagem e na conferência."""
    tipos = {"auditoria": {"APROVADO", "REVISAR"}, "relatorio": {"GERADO"},
             "captura": {"CONCLUIDO", "INCOMPLETO", "COM_FALHAS"}}
    campos = ("id", "utc", "tipo", "estado", "titulo", "versao")
    if not isinstance(m, dict) or any(not isinstance(m.get(k), str) or not m[k] for k in campos):
        raise ValueError("Metadados incompletos no manifesto.")
    if m["id"] != ident or m["estado"] not in tipos.get(m["tipo"], ()):
        raise ValueError("Identificação inválida no manifesto.")
    momento = datetime.fromisoformat(m["utc"])
    if momento.utcoffset() != timedelta(0) or not ident.startswith(momento.strftime("%Y%m%d-%H%M%SZ-")):
        raise ValueError("A data UTC do manifesto diverge do ID.")
    if not m["titulo"].isprintable():
        raise ValueError("Título inválido no manifesto.")
    esperados = REGISTRO if m["tipo"] == "captura" else REGISTRO | ARQUIVOS
    if not isinstance(m.get("arquivos"), dict) or set(m["arquivos"]) != esperados:
        raise ValueError("Lista de arquivos divergente.")
    for v in m["arquivos"].values():
        if (not isinstance(v, dict) or type(v.get("bytes")) is not int or
                not 0 < v["bytes"] <= 50_000_000 or not isinstance(v.get("sha256"), str) or
                not re.fullmatch(r"[a-f0-9]{64}", v["sha256"])):
            raise ValueError("Tamanho ou SHA-256 inválido no manifesto.")


def conferir(ident):
    m = ler_manifesto(ident)
    for nome, v in m["arquivos"].items():
        f = historico()/ident/nome
        if f.is_symlink() or not f.is_file() or f.stat().st_size != v["bytes"]:
            raise ValueError(f"Arquivo ausente, alterado ou inválido — {nome}.")
        if sha256(f.read_bytes()).hexdigest() != v["sha256"]:
            raise ValueError(f"Conteúdo divergente — {nome}.")
    print(f"{ident}  Integridade local OK  {m['tipo']}  {m['estado']}")


def listar():
    pai = historico()
    if not pai.exists():
        print("Histórico vazio.")
        return
    ids = [d.name for d in pai.iterdir() if ID.fullmatch(d.name)]
    if not ids:
        print("Histórico vazio.")
    lista = []
    for ident in ids:
        try:
            m = ler_manifesto(ident)
            stamp = datetime.fromisoformat(m["utc"])
            lista.append((stamp, ident, m["tipo"], m["estado"], m["titulo"][:160]))
        except (OSError, ValueError, RecursionError):
            print(ident, "Manifesto indisponível ou inválido")
    for _, ident, tipo, estado, titulo in sorted(lista, reverse=True):
        print(ident, tipo, estado, titulo, sep="  ")
