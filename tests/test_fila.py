"""A fila do Muse e as dúvidas respondidas no app. Sem rede."""
import functools
import http.server
import json
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from robo import candidatura as c, fila, muse, navegador
from tests.test_candidatura import Quieto
from tests.test_muse import CURRICULO, VAGA, campo

AGORA = datetime(2026, 12, 30, 15, tzinfo=timezone.utc)


class BancoFalso:
    def __init__(self, *vagas):
        self.linhas, self.respostas, self.ids, self.prontas = list(vagas), {}, [v["id"] for v in vagas], {}
        self.situacoes = []
    def candidaturas_do_muse(self): return list(self.ids)
    def vagas_por_id(self, ids): return [v for v in self.linhas if v["id"] in ids]
    def situar_candidatura(self, id_, **campos): self.situacoes.append((campos["situacao"], campos["faltam"], campos["recado"]))
    def duvidas(self): return [d for ch, d in self.respostas.items() if ch.startswith("vaga:")]
    def respostas_prontas(self): return {ch: d["resposta"] for ch, d in self.respostas.items() if d["resposta"]}
    def apagar_duvidas(self, id_): self.respostas = {ch: d for ch, d in self.respostas.items() if not ch.startswith(f"vaga:{id_}:")}
    def perguntar_no_app(self, linhas):
        for l in linhas:
            self.respostas.setdefault(l["chave"], {**l, "resposta": None, "dispensada": False})
    def guardar_aprendidas(self, respostas):
        for ch, r in respostas.items():
            self.respostas[ch]["resposta"] = self.respostas[ch]["resposta"] or r


def vaga(letra, **resto):
    return dict(VAGA, id=f"id-{letra}", chave=letra * 40, status="aprovada", descricao="Testes", **resto)


class Fila(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.pasta = Path(pasta.name) / "candidaturas"
        self.a, self.b = vaga("a"), vaga("b")
        self.banco = BancoFalso(self.a, self.b)
        for v in (self.a, self.b):
            muse.limpar_conferencia(self.pasta, v)
            muse.guardar_pacote(self.pasta, v, {})

    def ler(self, agora=AGORA):
        fila.atualizar(self.banco, self.pasta, agora)
        return json.loads((self.pasta / "fila" / "fila.json").read_text(encoding="utf-8"))

    def estados(self, **k):
        return [v["estado"] for v in self.ler(**k)["vagas"]]

    def contar(self, letra, **pedido):
        """O Muse grava o arquivo dele, e o robô registra."""
        trocas = muse.como_registrar(self.pasta, self.a if letra == "a" else self.b)
        Path(trocas["grave_em"]).write_text(json.dumps(pedido), encoding="utf-8")
        for arquivo in muse.pedidos_de_conferencia(self.pasta):
            muse.registrar_pedido(arquivo, self.banco.linhas, CURRICULO, lambda v: ({}, {}), [], lambda v: "x.pdf",
                                  lambda v, situacao, faltam, recado: self.banco.situacoes.append((situacao, faltam, recado)),
                                  lambda perguntas, novas: (self.banco.perguntar_no_app(perguntas), self.banco.guardar_aprendidas(novas)))
        return json.loads(Path(trocas["leia_em"]).read_text(encoding="utf-8"))

    def marcar(self, codigo, ponto, agora=AGORA):
        fila.marcar(self.pasta, codigo * 12, ponto, agora)

    def test_uma_vaga_por_vez_e_a_mais_antiga_primeiro(self):
        self.assertEqual(self.ler()["proxima"], "a" * 12)
        self.marcar("a", fila.COM_O_MUSE)
        self.assertEqual((self.ler()["proxima"], self.estados()), (None, ["com_o_muse", "nova"]))
        self.marcar("a", fila.REVISAO)
        self.assertEqual(self.ler()["proxima"], "b" * 12)

    def test_muse_interrompido_devolve_a_vaga(self):
        self.marcar("b", fila.COM_O_MUSE)
        self.assertIsNone(self.ler(AGORA + timedelta(minutes=29))["proxima"])
        self.assertEqual(self.ler(AGORA + timedelta(minutes=31))["proxima"], "b" * 12, "a que já começou passa na frente")

    def test_envio_sem_confirmacao_nunca_volta_para_a_fila(self):
        self.marcar("a", fila.ENVIANDO)
        self.assertIsNone(self.ler(AGORA + timedelta(minutes=29))["proxima"], "uma por vez também ao enviar")
        for minutos in (31, 90):
            self.assertEqual(self.ler(AGORA + timedelta(minutes=minutos))["proxima"], "b" * 12)
        self.assertEqual(len(self.banco.situacoes), 1, "avisa uma vez só")
        self.assertIn("Confira no site", self.banco.situacoes[0][2])

    def test_duvida_vai_para_o_app_e_a_resposta_volta(self):
        self.contar("a", situacao="comecei")
        pcd, cnpj = "Você é uma pessoa com deficiência (PcD)?", "Você possui CNPJ ativo?"
        self.contar("a", situacao="esperando", duvidas=[{"pergunta": pcd, "tipo": "escolha", "opcoes": ["Sim", "Não"]}, {"pergunta": cnpj}])
        self.assertEqual([(s, f) for s, f, _ in self.banco.situacoes], [("muse", 0), ("muse", 2)])
        self.assertIn("2 perguntas", self.banco.situacoes[-1][2])
        agora = datetime.now(timezone.utc)
        self.assertEqual((self.estados(agora=agora), self.ler(agora)["proxima"]), (["esperando_a_pessoa", "nova"], "b" * 12), "a fila não para")
        duvidas = self.banco.duvidas()
        self.assertEqual([(d["tipo"], d["opcoes"]) for d in duvidas], [("escolha", ["Sim", "Não"]), ("texto", [])])
        duvidas[0]["resposta"] = "Não"
        self.assertEqual(self.estados(agora=agora)[0], "esperando_a_pessoa", "falta uma")
        duvidas[1]["dispensada"] = True
        lida = self.ler(agora)
        self.assertEqual((lida["proxima"], lida["vagas"][0]["respostas_da_pessoa"]),
                         ("a" * 12, [{"pergunta": pcd, "resposta": "Não"}, {"pergunta": cnpj, "decida": True}]))

    def test_guarda_na_hora_o_que_a_pessoa_respondeu(self):
        motivo, prontas = "Por que você quer trabalhar na nossa empresa?", {"voce e uma pessoa com deficiencia pcd": "Não", "voce possui cnpj ativo": "Sim"}
        self.contar("a", situacao="esperando", duvidas=[{"pergunta": "1. Você é uma pessoa com deficiência (PcD)? *", "opcoes": ["Sim", "Não"]}, {"pergunta": "Você possui CNPJ ativo?"},
                                                         {"pergunta": motivo}, {"pergunta": "Qual é o seu CPF?"}])
        for d, r in zip(self.banco.duvidas(), ("Não", "Sim", "Gosto do produto", "SEGREDO")):
            d["resposta"] = r
        self.ler()
        gerais = lambda: {ch: d for ch, d in self.banco.respostas.items() if not ch.startswith("vaga:")}
        self.assertEqual({ch: d["resposta"] for ch, d in gerais().items()}, prontas, "antes de o Muse terminar")
        self.assertEqual((gerais()["voce e uma pessoa com deficiencia pcd"]["pergunta"], gerais()["voce e uma pessoa com deficiencia pcd"]["opcoes"]), ("Você é uma pessoa com deficiência (PcD)?", ["Sim", "Não"]))
        self.banco.respostas["voce possui cnpj ativo"]["resposta"] = "Mudei"
        self.ler()
        self.assertEqual(self.banco.respostas["voce possui cnpj ativo"]["resposta"], "Mudei", "o que ela mudar em Respostas prontas vale")
        self.banco.respostas["voce possui cnpj ativo"]["resposta"] = "Sim"
        self.assertEqual(fila.anteriores(self.pasta), [{"pergunta": motivo, "resposta": "Gosto do produto", "empresa": "Empresa Exemplo"}])
        self.contar("a", situacao="revisao")
        self.assertIn("Pronta para você conferir", self.banco.situacoes[-1][2])
        self.ler()
        self.assertEqual({ch: d["resposta"] for ch, d in self.banco.respostas.items()}, prontas)
        self.assertNotIn("SEGREDO", (self.pasta / "fila" / "anteriores.json").read_text(encoding="utf-8"))

    def test_enviada_ou_cancelada_limpa_as_duvidas(self):
        self.contar("a", situacao="esperando", duvidas=[{"pergunta": "Você possui CNPJ ativo?"}])
        self.banco.ids.remove("id-a")
        self.assertEqual([v["codigo"] for v in self.ler()["vagas"]], ["b" * 12])
        self.assertEqual(self.banco.respostas, {})
        self.banco.ids.clear()
        self.assertEqual(self.ler(), {"proxima": None, "vagas": []})

    def test_cancelada_depois_de_responder_nao_perde_a_resposta(self):
        self.contar("a", situacao="esperando", duvidas=[{"pergunta": "Qual é a sua raça/cor?"}])
        self.banco.duvidas()[0]["resposta"] = "Prefiro não informar"
        self.banco.ids.remove("id-a")
        self.ler()
        self.assertEqual(self.banco.respostas_prontas(), {"qual e a sua raca cor": "Prefiro não informar"})

    def test_travou_sai_da_fila_e_o_erro_fica_anotado(self):
        self.contar("a", situacao="travou", erros=["A vaga fechou"])
        self.assertEqual(self.banco.situacoes, [("parou", 0, "O Muse parou: A vaga fechou")])
        erros = json.loads((self.pasta / "fila" / "erros.json").read_text(encoding="utf-8"))["erros"]
        self.assertEqual([(e["erro"], e["vaga"]) for e in erros], [("A vaga fechou", "QA Pleno · Empresa Exemplo")])
        self.assertEqual(self.ler()["proxima"], "b" * 12)
        self.assertEqual(c.registros(self.pasta), [{}, {}], "a fila não se mistura com os registros de candidatura")

    def test_pagina_e_duvida_no_mesmo_arquivo_nao_pergunta_duas_vezes(self):
        rotulo = "Você possui CNPJ ativo?"
        self.contar("a", situacao="esperando", endereco="https://carreiras.example.com/1", campos=[campo(1, rotulo), campo(2, "Tem experiência com viagens?")],
                    respostas=[], duvidas=[{"pergunta": rotulo}])
        self.assertEqual(sorted(self.banco.respostas), ["tem experiencia com viagens", f"vaga:id-a:{c.pergunta_limpa(rotulo)}"])
        self.assertEqual(c.respostas_prontas({ch: "Sim" for ch in self.banco.respostas}), {"tem experiencia com viagens": "Sim"})

    def test_aviso_ruim_vira_erro(self):
        for pedido in ({"situacao": "enviei"}, {"situacao": "travou", "erros": 5}, {"situacao": ["esperando"]}):
            with self.subTest(pedido):
                self.assertTrue(self.contar("a", **pedido)["erro"])
        self.assertEqual(fila.linhas_das_duvidas("x", ["texto", {}, {"pergunta": "???"}, {"pergunta": "Qual turno?", "tipo": "lista", "opcoes": ["Só uma"]}]),
                         [{"chave": "vaga:x:qual turno", "pergunta": "Qual turno?", "opcoes": [], "tipo": "texto"}])

    def test_pedido_novo_recomeca(self):
        self.marcar("a", fila.REVISAO)
        muse.limpar_conferencia(self.pasta, self.a)
        self.assertEqual(self.estados()[0], "nova")


class NoApp(unittest.TestCase):
    def test_responder_as_perguntas_na_vaga(self):
        """O app de verdade, com os dados de exemplo: responde uma, confirma a que o Muse escreveu e vê o recado."""
        docs = Path(__file__).parents[1] / "docs"
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as pasta, \
                http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quieto, directory=docs)) as servidor:
            threading.Thread(target=servidor.serve_forever, daemon=True).start()
            try:
                with navegador.Janela(Path(pasta) / "perfil", visivel=False) as janela:
                    pagina = janela.contexto.new_page()
                    pagina.set_default_timeout(8000)
                    pagina.route("**/config.js", lambda rota: rota.fulfill(content_type="text/javascript", body='export const SUPABASE_URL = "", SUPABASE_CHAVE_PUBLICA = "";'))
                    pagina.goto(f"http://127.0.0.1:{servidor.server_port}/index.html")
                    pagina.get_by_text("O Muse tem 2 perguntas").click()
                    pagina.get_by_role("button", name="Responder 2 perguntas").click()
                    pagina.get_by_text("Sim", exact=True).click()
                    pagina.get_by_role("button", name="Enviar respostas").click()
                    pagina.get_by_text("O Muse continua daqui a pouco").wait_for()
                    self.assertEqual(pagina.get_by_role("button", name="Responder").count(), 0)
                    duvidas = pagina.evaluate("import('./dados.js').then((m) => m.dados.carregar()).then((d) => d.duvidas.map((x) => [x.resposta, x.dispensada]))")
                    self.assertEqual(duvidas, [["Sim", False], ["Gosto de produtos usados todos os dias.", False]], "a do Muse já vem escrita, e enviar confirma")
            except navegador.SemNavegador as erro:
                self.skipTest(str(erro))
            finally:
                servidor.shutdown()

    def test_o_comeco_da_chave_e_o_mesmo_no_app(self):
        self.assertIn(f'startsWith("{fila.DUVIDA}")', (Path(__file__).parents[1] / "docs" / "dados.js").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
