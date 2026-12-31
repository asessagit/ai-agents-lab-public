"""PDF A4 para o laboratório. Fontes internas, mapa Unicode e paginação local."""
import unicodedata
import zlib

from .blocos import larguras, quebrar_codigo

ESQ, LARGURA, TOPO, FIM = 40, 515, 772, 53
ALTURA_UTIL = TOPO - FIM
# Manter trechos curtos juntos sem deslocar uma página inteira de conteúdo.
LIMITE_JUNTO = ALTURA_UTIL / 3
AZUL, VERDE, BRANCO = ".07 .19 .29", "0 .40 .37", "1 1 1"
AJUSTES = str.maketrans({"−": "-", "→": "->", "←": "<-", "≥": ">=", "≤": "<=",
                         "✅": "[OK]", "❌": "[X]", "⚠": "[!]", "\ufe0f": ""})


def imprimivel(s):
    # Nunca descartar silenciosamente caracteres fora do alfabeto da fonte.
    return s.translate(AJUSTES).encode("cp1252", "backslashreplace").decode("cp1252")


# Larguras de Helvetica normal e negrito, em frações do tamanho da fonte.
# Em Helvetica normal, o i acentuado é mais largo que o i sem acento.
MEDIDAS = {
    "ijl": (.23, .28), " .,/I'": (.28, .28), "ft:;!": (.28, .34),
    "r": (.34, .39), "cksvxyz": (.50, .56), "w": (.73, .78),
    "m": (.84, .89), "M": (.84, .84), "W": (.95, .95), "@": (1.02, 1.02),
    "%": (.89, .89), "|()-[]": (.34, .34), "0123456789": (.56, .56),
}
LARGURAS = {c: valor for grupo, valor in MEDIDAS.items() for c in grupo}


def medida(c, negrito=False):
    if c in "ìíîï":
        return .28
    letra = unicodedata.normalize("NFD", c)[0]
    if letra in LARGURAS:
        return LARGURAS[letra][negrito]
    if letra.islower() and letra.isascii():
        return .62 if negrito else .56
    return .78 if letra.isascii() else 1.04


def linhas(s, largura, tam, negrito=False):
    limite = largura / tam
    espaco = medida(" ", negrito)
    linha = ""
    usado = 0
    for palavra in s.split():
        n = sum(medida(c, negrito) for c in palavra)
        if linha and usado + espaco + n > limite:
            yield linha
            linha, usado = "", 0
        if linha:
            linha += " "
            usado += espaco
        if n > limite:
            for c in palavra:
                largura_letra = medida(c, negrito)
                if usado + largura_letra > limite:
                    yield linha
                    linha, usado = "", 0
                linha += c
                usado += largura_letra
        else:
            linha += palavra
            usado += n
    if linha:
        yield linha


class Paginas:
    def __init__(self, marca):
        self.paginas = []
        self.marca = imprimivel(marca)
        self.nova()

    def faixa(self, base, altura, cor, x=ESQ, largura=LARGURA):
        self.ops.append(f"{cor} rg {x:.2f} {base:.2f} {largura:.2f} {altura:.2f} re f")

    def texto(self, s, x, y, tam, fonte="F1", cor=AZUL):
        hexstr = s.encode("cp1252").hex()
        self.ops.append(f"BT /{fonte} {tam} Tf {cor} rg {x:.2f} {y:.2f} Td <{hexstr}> Tj ET")

    def nova(self):
        self.ops = []
        self.paginas.append(self.ops)
        self.y = TOPO
        self.faixa(834, 8, VERDE, 0, 595)
        self.texto(self.marca, ESQ, 797, 9, "F2", VERDE)
        self.faixa(42, .8, VERDE)
        self.texto("AI AGENTS LAB     /     REDES IPv4", ESQ, 25, 8, "F2", VERDE)
        self.texto(f"Página {len(self.paginas)}", 495, 25, 9)

    def reservar(self, h):
        if self.y < TOPO and self.y < FIM + h:
            self.nova()


class Paragrafo:
    def __init__(self, b):
        self.tipo = b.tipo
        self.titulo = b.tipo.startswith("h")
        self.tam = {"h1": 19, "h2": 14, "h3": 12, "codigo": 9}.get(b.tipo, 10.5)
        self.passo = self.tam * 1.29
        s = imprimivel(b.texto)
        if b.tipo == "codigo":
            self.linhas = quebrar_codigo(s, 90)
        else:
            largura = LARGURA - 20 if b.tipo == "nota" else LARGURA
            self.linhas = list(linhas(s, largura, self.tam, self.titulo or b.tipo == "nota"))
        self.altura = len(self.linhas) * self.passo + 7 + (4 if self.titulo else 0)
        # Um trecho longo pode continuar em outra página.
        if self.titulo or (self.altura <= LIMITE_JUNTO and
                           (b.tipo in ("codigo", "nota") or len(self.linhas) <= 4)):
            self.reserva = self.altura
        else:
            self.reserva = (4 if b.tipo == "codigo" else 2) * self.passo + 4

    def desenhar(self, pag):
        codigo, nota = self.tipo == "codigo", self.tipo == "nota"
        fonte = "F3" if codigo else "F2" if self.titulo or nota else "F1"
        cor = BRANCO if codigo else VERDE if nota or self.tipo in ("h2", "h3") else AZUL
        if self.titulo and pag.y < TOPO:
            pag.y -= 4
        for i, linha in enumerate(self.linhas):
            # Em exemplos extensos, prefira a quebra entre grupos de linhas.
            novo_grupo = codigo and i > 0 and not self.linhas[i - 1].strip()
            quantidade = min(3, len(self.linhas) - i) if novo_grupo else 1
            pag.reservar(quantidade * self.passo + 4)
            if codigo or nota:
                pag.faixa(pag.y - self.passo - 2, self.passo + 3, AZUL if codigo else ".89 .96 .94")
            pag.texto(linha, ESQ + (9 if codigo or nota else 0), pag.y - self.tam, self.tam, fonte, cor)
            pag.y -= self.passo
        pag.y -= 7


class Tabela:
    tipo = "tabela"

    def __init__(self, rows):
        self.larguras = [n * LARGURA for n in larguras(rows)]
        self.linhas = []
        for i, row in enumerate(rows):
            partes = [list(linhas(imprimivel(s), w - 9, 9, i == 0))
                      for w, s in zip(self.larguras, row)]
            h = 5.8 + 11 * max(1, max(map(len, partes)))
            self.linhas.append((partes, h))
        cab = self.linhas[0][1]
        if cab > ALTURA_UTIL / 2:
            raise ValueError("Resuma o cabeçalho da tabela.")
        if any(cab + h > ALTURA_UTIL for _, h in self.linhas[1:]):
            raise ValueError("Linha muito longa para A4. Divida o texto em parágrafos.")
        self.altura = sum(h for _, h in self.linhas) + 9
        self.reserva = self.altura if self.altura <= LIMITE_JUNTO else sum(
            h for _, h in self.linhas[:2])

    def pintar(self, pag, i):
        cells, h = self.linhas[i]
        cor = AZUL if i == 0 else (".92 .95 .97" if i % 2 else BRANCO)
        pag.faixa(pag.y - h, h, cor)
        x = ESQ
        for col, width in zip(cells, self.larguras):
            for j, linha in enumerate(col):
                pag.texto(linha, x + 4, pag.y - 11 - 11*j, 9,
                          "F1" if i else "F2", AZUL if i else BRANCO)
            x += width
        pag.y -= h

    def desenhar(self, pag):
        self.pintar(pag, 0)
        for i in range(1, len(self.linhas)):
            if pag.y < FIM + self.linhas[i][1]:
                pag.nova()
                self.pintar(pag, 0)
            self.pintar(pag, i)
        pag.y -= 9


def paginar(blocos, carimbo):
    """Meça após as quebras de linha e reserve espaço antes de desenhar."""
    itens = [Tabela(b.linhas) if b.tipo == "tabela" else Paragrafo(b) for b in blocos]
    # De trás para frente, mantenha o título com o início da seção e uma
    # introdução curta com a tabela ou o exemplo que ela apresenta.
    for i in range(len(itens) - 2, -1, -1):
        atual, prox = itens[i], itens[i + 1]
        introduz = (atual.tipo == "p" and atual.altura <= 50 and
                    prox.tipo in ("codigo", "tabela") and prox.altura <= LIMITE_JUNTO)
        if atual.tipo.startswith("h") or introduz:
            grupo = atual.altura + prox.reserva
            if grupo <= ALTURA_UTIL:
                atual.reserva = grupo
    pag = Paginas(carimbo)
    for item in itens:
        if item.tipo == "h1" and pag.y < 300:
            pag.nova()
        pag.reservar(item.reserva)
        item.desenhar(pag)
    return pag.paginas


def stream(dados):
    dados = zlib.compress(dados)
    return (f"<< /Length {len(dados)} /Filter /FlateDecode >>\nstream\n".encode()
            + dados + b"\nendstream")


def mapa_unicode():
    mapa = []
    for n in range(32, 256):
        try:
            c = bytes([n]).decode("cp1252")
        except UnicodeDecodeError:
            continue
        mapa.append(f"<{n:02X}> <{ord(c):04X}>")
    partes = ["/CIDInit /ProcSet findresource begin 12 dict begin begincmap",
              "/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def",
              "/CMapName /LabUnicode def /CMapType 2 def",
              "1 begincodespacerange <00> <FF> endcodespacerange"]
    for i in range(0, len(mapa), 90):
        chunk = mapa[i:i+90]
        partes.extend([f"{len(chunk)} beginbfchar", *chunk, "endbfchar"])
    partes.append("endcmap CMapName currentdict /CMap defineresource pop end end")
    return stream("\n".join(partes).encode())


def pdf(blocos, carimbo):
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"", mapa_unicode()]
    for fonte in ("Helvetica", "Helvetica-Bold", "Courier"):
        objs.append((f"<< /Type /Font /Subtype /Type1 /BaseFont /{fonte} "
                     "/Encoding /WinAnsiEncoding /ToUnicode 3 0 R >>").encode())
    paginas = []
    for ops in paginar(blocos, carimbo):
        objs.append(stream("\n".join(ops).encode("ascii")))
        paginas.append(f"{len(objs) + 1} 0 R")
        objs.append(("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
                     "/Resources << /Font << /F1 4 0 R /F2 5 0 R /F3 6 0 R >> >> "
                     f"/Contents {len(objs)} 0 R >>").encode())
    objs[1] = f"<< /Type /Pages /Count {len(paginas)} /Kids [{' '.join(paginas)}] >>".encode()
    saida = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = ["0000000000 65535 f \n"]
    for i, obj in enumerate(objs, 1):
        offsets.append(f"{len(saida):010} 00000 n \n")
        saida.extend(f"{i} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref = len(saida)
    saida.extend((f"xref\n0 {len(offsets)}\n" + "".join(offsets)
                  + f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n").encode())
    return bytes(saida)
