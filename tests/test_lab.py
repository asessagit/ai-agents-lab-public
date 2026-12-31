"""Testes locais de caixa-preta. Execute com python3 -I -B -S tests/test_lab.py."""
import json
from pathlib import Path
import subprocess
import sys
import tomllib
import unittest

RAIZ = Path(__file__).resolve().parents[1]
SERVIDOR = RAIZ / "mcp" / "ipv4.py"


def pedido(numero, metodo, **params):
    m = {"jsonrpc": "2.0", "method": metodo, "params": params}
    if numero is not None:
        m["id"] = numero
    return m


def chamada(cidr, numero=2):
    return pedido(numero, "tools/call", name="calcular_subrede", arguments={"cidr": cidr})


def enviar(*mensagens):
    entrada = "".join((m if isinstance(m, str) else json.dumps(m)) + "\n" for m in mensagens)
    proc = subprocess.run(
        [sys.executable, "-I", "-B", "-S", str(SERVIDOR)], text=True,
        input=entrada, capture_output=True, check=True, cwd=RAIZ, timeout=8)
    return [json.loads(linha) for linha in proc.stdout.splitlines()]


def sessao(*consultas):
    return enviar(pedido(1, "initialize", protocolVersion="2025-11-25",
                         capabilities={}, clientInfo={"name": "ensaio", "version": "1"}),
                  pedido(None, "notifications/initialized"), *consultas)


def calcular(cidr):
    r = sessao(chamada(cidr))[-1]["result"]
    if r["isError"]:
        raise AssertionError(r["content"][0]["text"])
    return json.loads(r["content"][0]["text"])


class Protocolo(unittest.TestCase):
    def test_descoberta(self):
        inicio, lista = sessao(pedido(2, "tools/list"))
        self.assertEqual(inicio["result"]["serverInfo"]["name"], "redes_lab")
        self.assertEqual(inicio["result"]["protocolVersion"], "2025-11-25")
        self.assertIn("tools", inicio["result"]["capabilities"])
        ferramentas = lista["result"]["tools"]
        self.assertEqual([t["name"] for t in ferramentas], ["calcular_subrede"])
        self.assertTrue(ferramentas[0]["annotations"]["readOnlyHint"])

    def test_ping(self):
        self.assertEqual(enviar(pedido(0, "ping")), [{"id": 0, "jsonrpc": "2.0", "result": {}}])

    def test_json_invalido_e_recuperacao(self):
        falha, ok = enviar("{", pedido("b", "ping"))
        self.assertEqual(falha["error"]["code"], -32700)
        self.assertEqual(ok["id"], "b")

    def test_inicializacao_obrigatoria(self):
        self.assertEqual(enviar(chamada("1.1.1.1/24"))[0]["error"]["code"], -32002)

    def test_ferramenta_desconhecida(self):
        resposta = sessao(pedido(2, "tools/call", name="outra", arguments={}))
        self.assertEqual(resposta[-1]["error"]["code"], -32602)

    def test_parametro_extra(self):
        resposta = sessao(pedido(2, "tools/call", name="calcular_subrede",
                                  arguments={"cidr": "10.0.0.3/8", "extra": 1}))
        self.assertEqual(resposta[-1]["error"]["code"], -32602)


class Subredes(unittest.TestCase):
    def test_exemplo_ccna(self):
        r = calcular("192.168.10.70/26")
        self.assertEqual(r["rede"], "192.168.10.64/26")
        self.assertEqual(r["mascara"], "255.255.255.192")
        self.assertEqual(r["broadcast"], "192.168.10.127")
        self.assertEqual(r["primeiro"], "192.168.10.65")
        self.assertEqual(r["ultimo"], "192.168.10.126")
        self.assertEqual((r["utilizaveis"], r["total"]), (62, 64))
        self.assertTrue(r["entrada_na_faixa_util"])

    def test_limites(self):
        for x, valido in [(64, False), (65, True), (126, True), (127, False), (128, False)]:
            with self.subTest(x=x):
                self.assertIs(calcular(f"192.168.10.{x}/26")["entrada_na_faixa_util"], valido)

    def test_terceiro_octeto(self):
        r = calcular("172.16.70.12/20")
        self.assertEqual(r["rede"], "172.16.64.0/20")
        self.assertEqual(r["broadcast"], "172.16.79.255")
        self.assertEqual(r["utilizaveis"], 4094)

    def test_enlace_31(self):
        r = calcular("192.0.2.9/31")
        self.assertEqual((r["primeiro"], r["ultimo"], r["utilizaveis"]),
                         ("192.0.2.8", "192.0.2.9", 2))
        self.assertIsNone(r["broadcast"])

    def test_host_32(self):
        r = calcular("192.0.2.7/32")
        self.assertEqual((r["primeiro"], r["ultimo"], r["utilizaveis"]),
                         ("192.0.2.7", "192.0.2.7", 1))
        self.assertIsNone(r["broadcast"])

    def test_entradas_invalidas(self):
        casos = ["192.168.10.1", "300.0.0.2/24", "192.0.2.0/33", "::1/128", None, []]
        saida = sessao(*(chamada(v, i + 2) for i, v in enumerate(casos)))
        self.assertEqual(len(saida), len(casos) + 1)
        for x in saida[1:]:
            self.assertTrue(x["result"]["isError"])


class Configuracao(unittest.TestCase):
    def test_papeis(self):
        for papel in ("instrutor", "revisor"):
            arq = RAIZ / ".codex" / "agents" / (papel + ".toml")
            doc = tomllib.loads(arq.read_text(encoding="utf-8"))
            self.assertEqual(doc["name"], papel)
            self.assertTrue(doc["description"] and doc["developer_instructions"])

    def test_mcp_local(self):
        arquivo = RAIZ / ".codex" / "config.toml"
        if not arquivo.is_file():
            self.fail("Execute python3 -I -B -S scripts/ativar.py para gerar a configuração local.")
        doc = tomllib.loads(arquivo.read_text(encoding="utf-8"))
        self.assertEqual(doc["agents"]["max_concurrent_threads_per_session"], 2)
        srv = doc["mcp_servers"]["redes_lab"]
        self.assertEqual(srv["command"], "python3")
        self.assertEqual(srv["args"], ["-I", "-B", "-S", str(SERVIDOR)])
        self.assertEqual(srv["enabled_tools"], ["calcular_subrede"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
