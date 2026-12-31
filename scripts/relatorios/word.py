"""DOCX com parágrafos, tabelas nativas e cabeçalhos repetidos."""
from io import BytesIO
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZIP_DEFLATED

from .blocos import larguras, quebrar_codigo

NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W = 10080  # largura de texto em vigésimos de ponto, página A4
ESTILOS = {
    # corpo em meios-pontos, cor, negrito, espaço antes e depois
    "h1": (36, "123049", True, 210, 140), "h2": (26, "00675F", True, 215, 110),
    "h3": (23, "00675F", True, 175, 85), "p": (22, "153049", False, 0, 120),
    "codigo": (18, "123049", False, 0, 0), "nota": (22, "00675F", True, 60, 140),
    "cab": (19, "FFFFFF", True, 30, 30), "cel": (19, "153049", False, 25, 25),
    "marca": (18, "00675F", True, 0, 80),
}


def paragrafo(texto, tipo, nova_pagina=False, juntar_proximo=False):
    tam, cor, forte, antes, depois = ESTILOS[tipo]
    fonte = "Courier New" if tipo == "codigo" else "Calibri"
    titulo = tipo in ("h1", "h2", "h3")
    extra = "<w:keepNext/>" if titulo or juntar_proximo else ""
    if titulo or (tipo == "codigo" and texto.count("\n") < 20):
        extra += "<w:keepLines/>"
    if tipo == "p":
        extra += "<w:widowControl/>"
    if nova_pagina:
        extra += "<w:pageBreakBefore/>"
    if tipo in ("codigo", "nota"):
        extra += '<w:shd w:fill="E8F4F3"/>'
    extra += f'<w:spacing w:before="{antes}" w:after="{depois}"/>'
    if tipo in ("codigo", "nota"):
        extra += '<w:ind w:left="120" w:right="120"/>'
    if titulo:
        extra += f'<w:outlineLvl w:val="{int(tipo[-1])-1}"/>'
    runs = '<w:br/>'.join(f'<w:t xml:space="preserve">{escape(l)}</w:t>' for l in texto.split("\n"))
    return (f'<w:p><w:pPr>{extra}'
            f'</w:pPr><w:r><w:rPr><w:rFonts w:ascii="{fonte}" w:hAnsi="{fonte}"/>'
            + ("<w:b/>" if forte else "") +
            f'<w:color w:val="{cor}"/><w:sz w:val="{tam}"/></w:rPr>{runs}</w:r></w:p>')


def tabela(rows):
    widths = [round(W * n) for n in larguras(rows)]
    cols = "".join(f'<w:gridCol w:w="{n}"/>' for n in widths)
    pads = "".join(f'<w:{lado} w:w="{margem}" w:type="dxa"/>'
                   for lado, margem in (("top", 48), ("left", 62), ("bottom", 48), ("right", 62)))
    xml = [f'<w:tbl><w:tblPr><w:tblW w:w="{W}" w:type="dxa"/><w:tblLayout w:type="fixed"/>'
           f'<w:tblCellMar>{pads}</w:tblCellMar></w:tblPr><w:tblGrid>{cols}</w:tblGrid>']
    curta = len(rows) <= 8 and max(len(c) for row in rows for c in row) <= 60
    for i, row in enumerate(rows):
        bg = "123049" if not i else ("EDF4F7" if i % 2 else "FFFFFF")
        cab = "<w:tblHeader/>" if not i else ""
        xml.append(f"<w:tr><w:trPr><w:cantSplit/>{cab}</w:trPr>")
        juntar = i < len(rows) - 1 and (i == 0 or curta)
        for x, width in zip(row, widths):
            valor = paragrafo(x, "cel" if i else "cab", juntar_proximo=juntar)
            xml.append(f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/>'
                       f'<w:shd w:fill="{bg}"/></w:tcPr>{valor}</w:tc>')
        xml.append("</w:tr>")
    return "".join(xml) + "</w:tbl>"


def docx(blocos, carimbo):
    body = [paragrafo(carimbo, "marca")]
    for i, b in enumerate(blocos):
        if b.tipo == "tabela":
            body.append(tabela(b.linhas))
        elif b.tipo == "codigo":
            body.append(paragrafo("\n".join(quebrar_codigo(b.texto)), b.tipo))
        else:
            introduz = (b.tipo == "p" and len(b.texto) <= 250 and i + 1 < len(blocos)
                        and blocos[i + 1].tipo in ("codigo", "tabela"))
            body.append(paragrafo(b.texto, b.tipo, nova_pagina=i > 0 and b.tipo == "h1",
                                  juntar_proximo=introduz))
    sect = ('<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
            '<w:pgMar w:top="830" w:right="913" w:bottom="830" w:left="913" '
            'w:header="450" w:footer="450" w:gutter="0"/></w:sectPr>')
    memoria = BytesIO()
    with ZipFile(memoria, "w", ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", """<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>""")
        z.writestr("_rels/.rels", """<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>""")
        z.writestr("word/document.xml", f'<w:document xmlns:w="{NS}"><w:body>'
                   + "".join(body) + sect + "</w:body></w:document>")
    return memoria.getvalue()
