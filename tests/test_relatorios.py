"""Testes locais da v1.1. Todos os arquivos de teste ficam em diretórios temporários."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))

from relatorios import arquivo
from relatorios.auditoria import auditar, calcular, dados_lab03, primeiro_livre, tabela_md
from relatorios.blocos import LIMITE_TEXTO, analisar, normalizar
from relatorios.eventos import Eventos, importar
from relatorios.impressao import linhas, paginar
from relatorios.word import NS


MD = """# Exercício IPv4 — Conferência

## Cálculo

> Rede válida, 14 posições.

| Rede | Máscara |
|---|---|
| 192.168.11.16/28 | 255.255.255.240 |

~~~bash
git rev-parse --show-toplevel
~~~
"""


def textos_por_pagina(md):
    """Inspecionar os comandos de texto do PDF sem exigir um leitor externo."""
    return [[bytes.fromhex(t).decode("cp1252") for t in re.findall(r"<([0-9a-f]*)> Tj", "\n".join(ops))]
            for ops in paginar(analisar(md), "Teste")]


class Paginacao(unittest.TestCase):
    def test_calculos_com_titulo_e_introducao(self):
        contas = [f"Bloco {i:02}  {i:08b} AND 11111100" for i in range(11)]
        md = ("# Aula\n" + "Linha\n" * 28 + "## Revisor\nCálculos em binário\n~~~\n"
              + "\n".join(contas) + "\n~~~\n")
        paginas = textos_por_pagina(md)
        self.assertEqual(len(paginas), 2)
        self.assertNotIn("Revisor", paginas[0])
        inicio = paginas[1].index("Revisor")
        self.assertEqual(paginas[1][inicio:], ["Revisor", "Cálculos em binário", *contas])

    def test_largura_de_letra_acentuada(self):
        self.assertEqual(list(linhas("iiiii", 12, 10)), ["iiiii"])
        self.assertEqual(list(linhas("ííííí", 12, 10)), ["íííí", "í"])

    def test_tabela_curta_com_celulas_quebradas(self):
        md = ("# Aula\n" + "Linha\n" * 29 + "Espaço disponível\n"
              + tabela_md(["Bloco livre", "Anotações"],
                          [[f"Rede {i}", "Para expansão " * 10] for i in range(3)]))
        paginas = textos_por_pagina(md)
        self.assertEqual(len(paginas), 2)
        for dado in ("Espaço disponível", "Bloco livre", "Rede 0", "Rede 1", "Rede 2"):
            self.assertNotIn(dado, paginas[0])
            self.assertEqual(paginas[1].count(dado), 1)

    def test_tabela_extensa_repete_cabecalho_sem_perder_linhas(self):
        nomes = [f"Rede {i}" for i in range(120)]
        paginas = textos_por_pagina("# Aula\n" + tabela_md(["Segmento"], [[n] for n in nomes]))
        self.assertGreaterEqual(len(paginas), 3)
        for pagina in paginas:
            self.assertEqual(pagina.count("Segmento"), 1)
            self.assertTrue(any(s.startswith("Rede ") for s in pagina))
        self.assertEqual([s for p in paginas for s in p if s.startswith("Rede ")], nomes)

    def test_codigo_longo_sem_omissao_ou_pagina_vazia(self):
        linhas = [f"Etapa {i}" for i in range(150)]
        paginas = textos_por_pagina("# Aula\n~~~\n" + "\n".join(linhas) + "\n~~~")
        self.assertGreaterEqual(len(paginas), 3)
        for pagina in paginas:
            self.assertTrue(any(s.startswith("Etapa ") for s in pagina))
        self.assertEqual([s for p in paginas for s in p if s.startswith("Etapa ")], linhas)

    def test_docx_une_bloco_curto_e_linhas_da_tabela(self):
        md = ("# Aula\n" + tabela_md(["Rede"], [["192.0.2.0/24"], ["192.0.3.0/24"]])
              + "\n~~~bash\ngit rev-parse --show-toplevel\n~~~")
        dados, _ = arquivo.renderizar(md, "hoje")
        with ZipFile(io.BytesIO(dados["relatorio.docx"])) as z:
            doc = ET.fromstring(z.read("word/document.xml"))
        ns = {"w": NS}
        comando = next(p for p in doc.findall(".//w:body/w:p", ns)
                       if "git rev-parse" in "".join(p.itertext()))
        self.assertIsNotNone(comando.find("w:pPr/w:keepLines", ns))
        linhas = doc.findall(".//w:tr", ns)
        self.assertEqual(len(linhas), 3)
        self.assertIsNotNone(linhas[1].find(".//w:keepNext", ns))
        self.assertIsNone(linhas[2].find(".//w:keepNext", ns))


class Relatorios(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.raiz = Path(pasta.name)
        escopo = patch.object(arquivo, "ROOT", self.raiz)
        escopo.start()
        self.addCleanup(escopo.stop)
        self.saida = redirect_stdout(io.StringIO())
        self.saida.__enter__()
        self.addCleanup(self.saida.__exit__, None, None, None)

    def gerar(self):
        eventos = Eventos()
        eventos.adicionar("teste.local")
        return arquivo.salvar("relatorio", "GERADO", eventos, MD)

    def test_gerar_quatro_formatos(self):
        ident = self.gerar()
        arquivo.conferir(ident)
        pasta = arquivo.historico()/ident
        self.assertEqual((pasta/"relatorio.md").read_text(), MD)
        html = (pasta/"relatorio.html").read_text()
        self.assertIn("192.168.11.16/28", html)
        self.assertIn("<table>", html)
        self.assertNotIn("https://", html)
        pdf = (pasta/"relatorio.pdf").read_bytes()
        self.assertTrue(pdf.startswith(b"%PDF-") and pdf.endswith(b"%%EOF\n"))
        self.assertIn(b"/ToUnicode", pdf)
        self.assertIn(b"/MediaBox [0 0 595 842]", pdf)
        xref = int(pdf.split(b"startxref\n")[-1].splitlines()[0])
        self.assertEqual(pdf[xref:xref+4], b"xref")
        with ZipFile(pasta/"relatorio.docx") as z:
            self.assertIsNone(z.testzip())
            for arq in z.namelist():
                ET.fromstring(z.read(arq))
            xml = z.read("word/document.xml")
            self.assertIn(b"<w:tbl>", xml)
            self.assertIn(b"git rev-parse --show-toplevel", xml)

    def test_anteriores_preservados(self):
        a, b = self.gerar(), self.gerar()
        self.assertNotEqual(a, b)
        for ident in (a, b):
            arquivo.conferir(ident)
        arquivo.listar()

    def test_alteracao_mesmo_tamanho(self):
        ident = self.gerar()
        f = arquivo.historico()/ident/"relatorio.md"
        f.write_text(MD.replace(".16/", ".32/"))
        with self.assertRaisesRegex(ValueError, "divergente"):
            arquivo.conferir(ident)

    def test_manifesto_incompleto(self):
        ident = self.gerar()
        f = arquivo.historico()/ident/"manifesto.json"
        obj = json.loads(f.read_text())
        del obj["arquivos"]["eventos.jsonl"]
        f.write_text(json.dumps(obj))
        with self.assertRaises(ValueError):
            arquivo.conferir(ident)

    def test_manifesto_invalido_rejeitado_em_ambos_os_comandos(self):
        ident = self.gerar()
        f = arquivo.historico()/ident/"manifesto.json"
        original = json.loads(f.read_text())
        for campo, valor in (("utc", None), ("utc", "2000-01-01T00:00:00+00:00"),
                             ("arquivos", list(original["arquivos"])), ("titulo", "\x1b")):
            with self.subTest(campo=campo, valor=valor):
                obj = dict(original)
                if valor is None:
                    del obj[campo]
                else:
                    obj[campo] = valor
                f.write_text(json.dumps(obj))
                with self.assertRaises(ValueError):
                    arquivo.conferir(ident)
                with redirect_stdout(io.StringIO()) as saida:
                    arquivo.listar()
                self.assertIn("inválido", saida.getvalue())

    def test_limite_antes_da_composicao_de_acentos(self):
        longo = "# Aula\n" + "e\u0301" * (LIMITE_TEXTO // 2) + "fim"
        with patch("sys.stdin", io.StringIO(longo)), self.assertRaisesRegex(ValueError, "200 mil"):
            arquivo.entrada("-", {".md"})
        exato = "# " + "x" * (LIMITE_TEXTO - 2)
        self.assertEqual(normalizar(normalizar(exato)), exato)

    def test_limite_das_celulas_inclui_cabecalho(self):
        valido = "# Teste\n" + tabela_md(["A" * 600], [["B"]])
        self.assertEqual(len(analisar(valido)[1].linhas[0][0]), 600)
        with self.assertRaisesRegex(ValueError, "Cabeçalho"):
            analisar("# Teste\n" + tabela_md(["A" * 601], [["B"]]))

    def test_caractere_incompativel_com_xml_nao_cria_docx_invalido(self):
        for c in ("\ufffe", "\uffff", "\ud800"):
            with self.assertRaises(ValueError):
                arquivo.salvar("relatorio", "GERADO", Eventos(), "# Teste\nRelato " + c)
        self.assertFalse(arquivo.historico().exists())

    def test_links_e_travessia(self):
        (self.raiz/"resultados").symlink_to(self.raiz)
        with self.assertRaises(ValueError):
            self.gerar()
        for caminho in ("../arquivo.md", "labs/../teste.md", "/tmp/a.md", "resultados/a.md"):
            with self.assertRaises(ValueError):
                arquivo.entrada(caminho, {".md"})
        with self.assertRaises(ValueError):
            arquivo.conferir("../x")

    def test_entrada_invalida_nao_cria_saida(self):
        for md in ("", "texto sem título", "# Início\n~~~\nbloco", "# Teste\n| a | b |\n|---|\n"):
            with self.assertRaises(ValueError):
                arquivo.salvar("relatorio", "GERADO", Eventos(), md)
        self.assertFalse(arquivo.historico().exists())

    def test_bloqueia_segredos_comuns(self):
        for dado in ("senha=teste", "Authorization: Bearer exemplo", "token: privado",
                     "-----BEGIN PRIVATE KEY-----", "https://github.com/login/device"):
            with self.assertRaises(ValueError):
                normalizar("# A\n" + dado)

    def test_escape_html_e_acentos(self):
        dados, avisos = arquivo.renderizar("# Redes\n<script>teste()</script> São Paulo ✅\n", "hoje")
        self.assertIn("&lt;script&gt;", dados["relatorio.html"].decode())
        self.assertIn("São Paulo ✅", dados["relatorio.md"].decode())
        self.assertTrue(avisos)

    def test_multiplas_paginas(self):
        md = "# Grande\n| IP | Nome |\n|---|---|\n" + "| 192.0.2.1 | Teste |\n"*120
        pdf = arquivo.renderizar(md, "hoje")[0]["relatorio.pdf"]
        self.assertGreaterEqual(pdf.count(b"/Type /Page "), 3)

    def test_cli_isolada(self):
        destino = self.raiz/"demo"
        destino.mkdir()
        for nome in ("scripts", "labs", "mcp"):
            shutil.copytree(RAIZ/nome, destino/nome)
        shutil.copyfile(RAIZ/"VERSION", destino/"VERSION")

        def executar(*args, stdin=None):
            return subprocess.run([sys.executable, "-I", "-B", "-S", "scripts/lab.py", *args],
                                  cwd=destino, input=stdin, capture_output=True,
                                  text=True, timeout=15)

        self.assertEqual(executar("auditar", "labs/03-vlsm.json").returncode, 0)
        self.assertFalse((destino/"resultados").exists())
        p = executar("auditar", "labs/03-vlsm.json", "--registrar")
        self.assertEqual(p.returncode, 0, p.stderr)
        ident = p.stdout.split("\nID ")[1].splitlines()[0]
        self.assertIn(ident, executar("historico").stdout)
        self.assertEqual(executar("conferir", ident).returncode, 0)
        self.assertEqual(executar("gerar", "-", stdin=MD).returncode, 0)
        self.assertEqual(executar("auditar", "-", stdin="{").returncode, 2)
        self.assertEqual(executar("capturar", stdin='{"type":"turn.started"}\n').returncode, 1)
        self.assertEqual(executar("capturar", stdin='{"type":"turn.started"}\n{"type":"turn.completed"}\n').returncode, 0)


class Auditoria(unittest.TestCase):
    def setUp(self):
        self.plano = json.loads((RAIZ/"labs/03-vlsm.json").read_text())
        self.log = Eventos()
        self.segs = self.plano["segmentos"]

    def _avaliar(self):
        return auditar(self.plano, self.log.adicionar)

    def test_lab03_real(self):
        s, estado = self._avaliar()
        self.assertEqual(estado, "APROVADO")
        for termo in ("Financeiro de 192.168.10.208 até 192.168.10.223 (16 endereços)",
                      "192.168.11.16/28", "272 | 288", "240 | 224", "256 | 270", "12 | 14 | +2"):
            self.assertIn(termo, s)
        obs = [r for r in self.log.registros if r["evento"] == "mcp.resposta"]
        self.assertEqual(len(obs), 10)
        self.assertTrue(all(not r["resultado"]["entrada_na_faixa_util"] and not r["isError"] for r in obs))

    def test_proposta_incluida_por_engano(self):
        self.segs[8]["fase"] = "expansao"
        self.assertEqual(self._avaliar()[1], "REVISAR")

    def test_identifica_tres_conflitos(self):
        self.segs[-1]["cidr"] = "192.168.11.0/28"
        s, estado = self._avaliar()
        self.assertEqual(estado, "REVISAR")
        for nome in ("Gerenciamento", "R1–R2", "R1–R3"):
            self.assertIn("interseção com " + nome, s)

    def test_demanda_e_gateway(self):
        self.segs[0].update(demanda=127, gateway="192.168.10.127")
        s, estado = self._avaliar()
        self.assertEqual(estado, "REVISAR")
        self.assertIn("demanda maior", s)
        self.assertIn("gateway ou R1", s)

    def test_fora_da_rede_e_desalinhada(self):
        self.segs[-1]["cidr"] = "192.168.12.8/28"
        s, estado = self._avaliar()
        self.assertEqual(estado, "REVISAR")
        self.assertIn("fora do alinhamento", s)
        self.assertIn("fora do bloco", s)

    def test_menor_bloco(self):
        self.segs[0]["demanda"] = 40
        self.assertIn("bloco convencional menor", self._avaliar()[0])

    def test_enlace_e_rota(self):
        self.plano = {"titulo":"Exceções", "bloco":"0.0.0.0/0", "segmentos":[
            {"nome":"Enlace", "cidr":"192.0.2.8/31", "demanda":2},
            {"nome":"Host", "cidr":"192.0.2.10/32", "demanda":1}]}
        self.assertEqual(self._avaliar()[1], "APROVADO")
        self.assertIsNone(calcular("192.0.2.8/31")["broadcast"])
        self.assertEqual(primeiro_livre(0, 16, [(0, 2**32-1, "Tudo")]), 2**32)

    def test_entrada_invalida(self):
        for dado in (True, 0, -2, "3"):
            self.segs[0]["demanda"] = dado
            with self.assertRaises(ValueError):
                self._avaliar()
        self.assertFalse(self.log.registros)

    def test_sem_retorno_nao_aprova(self):
        with patch("relatorios.auditoria.subprocess.run") as executar:
            executar.return_value.stdout = ""
            with self.assertRaisesRegex(ValueError, "MCP"):
                self._avaliar()
        self.assertNotIn("APROVADO", self.log.jsonl())

    def test_tabelas_lab03_e_adulteracao(self):
        a, b, c, d = [], [], [], []
        for i, s in enumerate(self.segs, 1):
            n, cidr, dem = s["nome"], s["cidr"], s["demanda"]
            r = calcular(cidr)
            num = f"{i:02d}"
            a.append([num, n, cidr, r["mascara"], r["total"], r["utilizaveis"]])
            b.append([num, r["primeiro"], r["ultimo"], r["broadcast"], "Sucesso"])
            if s.get("fase") != "proposta":
                c.append([n, cidr, 32-int(cidr.split("/")[1]), dem, r["utilizaveis"], r["utilizaveis"]-dem])
                d.append([n, s["gateway"], n[-2:]+" "+s["extremo"] if "extremo" in s else "—"])
        e = [["Endereços alocados", 272, 288, "+16"], ["Endereços livres no /23", 240, 224, "−16"],
             ["Capacidade útil alocada", 256, 270, "+14"], ["Demanda total", 244, 256, "+12"],
             ["Capacidade útil ociosa", 12, 14, "+2"], ["Reservas de rede e broadcast", 16, 18, "+2"],
             ["Ocupação do /23", "53,125%", "56,25%", "+3,125 p.p."]]
        md = "\n\n".join(["# Plano de 192.168.10.0/23",
                          tabela_md(["Nº", "Segmento", "cidr", "Máscara", "Total", "Úteis"], a),
                          tabela_md(["Nº", "Primeiro host", "Último host", "Broadcast", "Execução"], b),
                          tabela_md(["Segmento", "CIDR", "h", "Demanda", "Úteis", "Folga"], c),
                          tabela_md(["Segmento", "Gateway ou R1", "Outro extremo"], d),
                          tabela_md(["Indicador", "Antes", "Depois", "Variação"], e)])
        for adulterar in (False, True):
            fonte = md.replace(".11.31 |", ".11.32 |").replace("272 | 288", "272 | 289") if adulterar else md
            plano, erros, balanco = dados_lab03(fonte)
            saida, estado = auditar(plano, self.log.adicionar, erros, balanco)
            self.assertEqual(estado, "REVISAR" if adulterar else "APROVADO")
            if adulterar:
                self.assertIn("Consulta 10", saida)
                self.assertIn("Balanço divergente", saida)

    def test_markdown_incompleto(self):
        with self.assertRaises(ValueError):
            dados_lab03(MD)
        self.assertEqual(analisar(MD)[3].linhas[1][0], "192.168.11.16/28")


class Captura(unittest.TestCase):
    def coletar(self, *itens):
        ev = Eventos()
        estado = importar((json.dumps(r) for r in itens), ev.adicionar)
        return estado, ev.jsonl()

    def test_dados_privados_nao_persistem(self):
        inicio = {"type":"turn.started", "thread_id":"privado"}
        item = {"type":"item.completed", "item":{"id":"privado", "type":"mcp_tool_call",
                "arguments":{"cidr":"192.0.2.0/24", "extra":"privado"},
                "result":"privado", "server":"redes_lab", "tool":"calcular_subrede"}}
        estado, s = self.coletar(inicio, item, {"type":"turn.completed"})
        self.assertNotIn("privado", s)
        self.assertIn("192.0.2.0/24", s)
        self.assertEqual(estado, "CONCLUIDO")

    def test_incompleto_e_falha(self):
        self.assertEqual(self.coletar({"type":"turn.started"})[0], "INCOMPLETO")
        self.assertEqual(self.coletar({"type":"turn.failed"})[0], "COM_FALHAS")
        with self.assertRaises(ValueError):
            self.coletar({"type":"desconhecido"})

    def test_configuracao_codex(self):
        doc = tomllib.loads((RAIZ/".codex/agents/auditor.toml").read_text())
        self.assertEqual(doc["name"], "auditor")
        self.assertTrue(doc["developer_instructions"] and doc["description"])
        for name in ("auditar-lab", "gerar-relatorio", "diagnostico-lab"):
            conteudo = (RAIZ/".agents/skills"/name/"SKILL.md").read_text()
            self.assertTrue(conteudo.startswith(f"---\nname: {name}\ndescription: "))


if __name__ == "__main__":
    unittest.main(verbosity=2)
