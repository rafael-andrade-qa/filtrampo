import contextlib
import copy
import io
import json
import tempfile
import unittest
from pathlib import Path
from urllib.error import HTTPError

from robo import avaliador, configurar, ia
from robo.__main__ import atender_app, esperar_atendendo, usar_curriculo
from robo.banco import Banco

CASOS = {c["nome"]: c for c in json.loads((Path(__file__).parent / "casos_ia.json").read_text(encoding="utf-8"))["casos"]}
FRACO, FORTE, OUTRA_AREA = (CASOS[n] for n in ("tarefas sem resultado", "currículo forte", "mudança de área"))


def resposta(nota=5, melhorias=(), perguntas=()):
    return {"criterios": {c: {"nota": nota, "motivo": "x"} for c in avaliador.CRITERIOS}, "parecer": "x", "pontos_fortes": [],
            "melhorias": [{"onde": o, "sugestao": s, "motivo": "x", "impacto": "alto"} for o, s in melhorias],
            "perguntas": [{"onde": o, "pergunta": "x"} for o in perguntas]}


class Api:
    """Responde como a API, sem rede."""
    def __init__(self, *respostas, parada="end_turn"):
        self.respostas, self.parada, self.pedidos = list(respostas), parada, []

    def __call__(self, endereco, corpo, chave):
        self.pedidos.append((endereco, corpo, chave))
        r = self.respostas.pop(0) if len(self.respostas) > 1 else self.respostas[0]
        if isinstance(r, Exception):
            raise r
        return {"stop_reason": self.parada, "usage": {"input_tokens": 1000, "output_tokens": 2000},
                "content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": json.dumps(r)}]}


class Ats(unittest.TestCase):
    def nota(self, caso, **mudar):
        return avaliador.ats({**caso["curriculo"], **mudar}, caso["vaga"])

    def test_separa_quem_combina_de_quem_nao_combina(self):
        forte, fraco, outra = (self.nota(c)["nota"] for c in (FORTE, FRACO, OUTRA_AREA))
        self.assertGreater(forte, 80)
        self.assertGreater(forte, fraco + 20)
        self.assertGreater(fraco, outra + 15)

    def test_assunto_do_titulo_que_o_curriculo_nao_tem_derruba_a_nota(self):
        texto = FORTE["vaga"]["descricao"]
        nota = lambda titulo, extra="": avaliador.ats(FORTE["curriculo"], {"titulo": titulo, "empresa": "Boa Vista", "local": "Remoto, Recife", "descricao": f"{texto}\n{extra}"})
        base = nota("QA Pleno")
        r = nota("QA Pleno - Migração de Dados (Salesforce)", "Migração de dados no Salesforce.")
        self.assertEqual(r["faltam"][:2], ["Migração de Dados", "Salesforce"])
        self.assertLess(r["nota"], base["nota"] - 20)
        # nível, cidade, empresa, chamada e o que o anúncio não repete não são assunto
        for titulo in ("[Vaga afirmativa] Pessoa Analista de QA Sênior | Remoto | Recife | Boa Vista", "QA Pleno (Time Fênix)", "12345 - ANALISTA DE TESTES (QA) PL"):
            self.assertEqual(nota(titulo)["nota"], base["nota"], titulo)
        area = avaliador.cargo_de({})
        self.assertEqual(avaliador.assunto({"titulo": "Analista de Testes CRM Dynamics", "descricao": "Dynamics é o CRM usado."}, area), ["crm dynamics"])

    def test_diz_o_que_a_vaga_pede_e_o_curriculo_nao_tem(self):
        r = self.nota(FRACO)
        self.assertIn("Kubernetes", r["faltam"])
        self.assertIn("Testes de API", r["tem"])
        self.assertTrue(any(d.startswith("Cypress só aparece na lista") for d in r["dicas"]))

    def test_estrutura_e_vaga_sem_requisito(self):
        self.assertTrue(any("e-mail" in d for d in self.nota(FORTE, contato=[])["dicas"]))
        self.assertNotIn("palavras", avaliador.ats(FORTE["curriculo"], {"titulo": "QA", "descricao": "Venha!"})["partes"])
        self.assertEqual(avaliador.ats(FORTE["curriculo"])["nota"], 100)


class Humana(unittest.TestCase):
    C = FRACO["curriculo"]

    def test_nome_e_contato_nao_vao_para_a_ia(self):
        api = Api(resposta())
        avaliador.humana(self.C, FRACO["vaga"], chave="k", enviar=api)
        enviado = json.dumps(api.pedidos[0][1], ensure_ascii=False)
        self.assertIn("[experiencias.0.itens.2]", enviado)
        for privado in (self.C["nome"], *self.C["contato"]):
            self.assertNotIn(privado, enviado)

    def test_sugestao_com_fato_novo_vira_confirmacao(self):
        novas = lambda s: avaliador.novidades(s, self.C)
        self.assertEqual(novas("Testei APIs com Postman no cálculo de frete, com 40 cenários."), [])
        self.assertEqual(novas("Reduzi os defeitos em 30%."), ["30"])
        self.assertIn("Kubernetes", novas("Testes em kubernetes."))
        self.assertIn("Globex", novas("Atendi a Globex nos testes."))
        self.assertIn("ISTQB", novas("ISTQB em andamento."))
        r = avaliador.conferir(resposta(melhorias=[("resumo.0", "Analista de QA com testes de API."), ("[experiencias.0.itens.0]", "Rodei 500 testes."),
                                                   ("contato.0", "x"), ("resumo.9", "x")]), self.C)
        self.assertEqual(([m["onde"] for m in r["melhorias"]], [m["onde"] for m in r["a_confirmar"]], r["sem_lugar"]), (["resumo.0"], ["experiencias.0.itens.0"], 2))

    def test_ferramenta_da_lista_ou_de_outro_cargo_nao_entra_em_um_cargo(self):
        frase = "Testes automatizados com Cypress"
        self.assertEqual(avaliador.novidades("Uso Cypress", self.C, "resumo.0"), [])
        self.assertIn("Cypress", avaliador.novidades(frase, self.C, "experiencias.0.itens.0"))
        self.assertIn("Cypress", avaliador.novidades("Analista de QA desde 2022, com Postman e Cypress.", self.C, "resumo.0"))
        self.assertIn("Cypress", avaliador.novidades("Uso Cypress na Loja Fictícia.", self.C, "resumo.0"))
        self.assertEqual(avaliador.novidades("Analista de QA desde 2022, com Postman.", self.C, "resumo.0"), [])
        self.assertIn("40", avaliador.novidades("Rodei 40 cenários", self.C, "experiencias.1.texto.0"))
        self.assertEqual(avaliador.novidades("Rodei 40 cenários", self.C, "experiencias.0.itens.0"), [])

    def test_plural_e_ordem_das_palavras_nao_sao_novidade(self):
        c = copy.deepcopy(self.C)
        c["experiencias"][1]["itens"] = ["Teste de Estresse", "Técnicas como teste de automação"]
        onde = "experiencias.1.texto.0"
        self.assertEqual(avaliador.novidades("Atuei com automação de testes e testes de estresse.", c, onde), [])
        self.assertIn("Performance", avaliador.novidades("Atuei com testes de carga.", c, onde))
        self.assertIn("Cypress", avaliador.novidades("Automação de testes com Cypress.", c, onde))

    def test_nota_e_calculada_aqui_e_fica_na_escala(self):
        self.assertEqual(avaliador.conferir(resposta(nota=7), self.C)["nota"], 70)
        self.assertEqual(avaliador.conferir(resposta(nota=99), self.C)["nota"], 100)

    def test_aplicar_nao_muda_o_original_nem_aceita_fato_novo(self):
        antes = copy.deepcopy(self.C)
        novo = avaliador.aplicar(self.C, [{"onde": "experiencias.0.itens.1", "sugestao": "Registro de defeitos no Jira"}, {"onde": "titulo", "sugestao": "Analista de testes"}])
        self.assertEqual((novo["experiencias"][0]["itens"][1], novo["titulo"]), ("Registro de defeitos no Jira", "Analista de testes"))
        self.assertEqual(self.C, antes)
        for m in ({"onde": "resumo.0", "sugestao": "10 anos de QA"}, {"onde": "formacao.0", "sugestao": "Analista de QA"}):
            with self.assertRaises(ValueError):
                avaliador.aplicar(self.C, [m])


class Troca(unittest.TestCase):
    def trocar(self, em_uso):
        class Falso(Banco):
            def __init__(self): self.gravados = []
            def cadastro(self): return {"user_id": "u1", "curriculo": em_uso}, []
            def _pedir(self, metodo, caminho, corpo=None, prefer=None):
                self.gravados.append((metodo, caminho, corpo))
                return [corpo]
        banco = Falso()
        with tempfile.TemporaryDirectory() as pasta:
            copia = usar_curriculo(Path(pasta), {"titulo": "antigo"}, {"titulo": "novo"}, banco)
            return banco.gravados, copia and json.loads(copia.read_text(encoding="utf-8")), len(list(Path(pasta).iterdir()))

    def test_guarda_o_anterior_e_troca_so_o_curriculo(self):
        self.assertEqual(self.trocar({"titulo": "antigo"}), ([("PATCH", "/rest/v1/cadastros?user_id=eq.u1", {"curriculo": {"titulo": "novo"}})], {"titulo": "antigo"}, 1))

    def test_nao_troca_se_a_pessoa_mudou_o_curriculo_no_app(self):
        self.assertEqual(self.trocar({"titulo": "mudado"}), ([], None, 0))


class PedidoDoApp(unittest.TestCase):
    C = FRACO["curriculo"]
    RESPOSTAS = [{"onde": "experiencias.0", "pergunta": "Usou Cypress?", "resposta": "Sim, automatizei 30 testes em Cypress"},
                 {"onde": "resumo.0", "pergunta": "E Selenium?", "resposta": "Usei na Imaginária e na Empresa Imaginária"}, {"onde": "titulo", "pergunta": "x", "resposta": " "}]

    def test_resposta_vale_como_fato_so_no_cargo_dela(self):
        frase = "Automatizei 30 testes em Cypress"
        self.assertEqual(avaliador.novidades(frase, self.C, "experiencias.0.texto.0", self.RESPOSTAS), [])
        self.assertIn("Cypress", avaliador.novidades(frase, self.C, "experiencias.1.texto.0", self.RESPOSTAS))
        self.assertIn("Selenium", avaliador.novidades("Usei Selenium", self.C, "experiencias.1.texto.0", self.RESPOSTAS))  # só a pergunta cita

    def test_resultado_para_a_tela(self):
        api = Api(resposta(6))
        r = avaliador.para_o_app(self.C, [dict(FRACO["vaga"], status="nova", nota=4), {"status": "descartada", "nota": 5, "descricao": "x"}], {}, self.RESPOSTAS, "k", api)
        self.assertEqual((r["nota"], r["ats"]["vagas"], r["ats"]["soltas"]), (60, 1, ["Cypress"]))
        self.assertIn("Kubernetes", r["ats"]["faltam"])
        enviado = api.pedidos[0][1]["messages"][0]["content"]
        self.assertEqual(enviado.count("Resposta:"), 2)

    class Banco:
        def __init__(self, pedido, curriculo): self.pedido, self.linha, self.fim = pedido, {"curriculo": curriculo, "habilidades": []}, None
        def pegar_avaliacao(self): return self.pedido
        def cadastro(self): return self.linha, []
        def vagas(self): return []
        def concluir_avaliacao(self, **campos): self.fim = campos

    def atender(self, banco, avaliar=lambda *_: {"nota": 1}, ler_chave=lambda: "k"):
        with contextlib.redirect_stdout(io.StringIO()):
            return atender_app(banco, {}, ler_chave, avaliar)

    def test_sem_chave_o_app_fica_sabendo(self):
        def sem_chave(): raise ia.ErroIA("Falta a chave da IA.")
        banco = self.Banco({"respostas": []}, self.C)
        self.atender(banco, ler_chave=sem_chave)
        self.assertEqual((banco.fim["situacao"], banco.fim["erro"]), ("erro", "Falta a chave da IA."))

    def test_atende_o_pedido_e_explica_a_falha(self):
        self.assertFalse(self.atender(self.Banco(None, self.C)))
        banco = self.Banco({"respostas": []}, self.C)
        self.assertTrue(self.atender(banco))
        self.assertEqual((banco.fim["situacao"], banco.fim["curriculo"], banco.fim["resultado"]), ("pronta", self.C, {"nota": 1}))
        def quebra(*_): raise KeyError("segredo interno")
        for curriculo, avaliar, texto in ((None, None, "Falta o currículo no Perfil."), (self.C, quebra, "A análise falhou. Tente de novo.")):
            banco = self.Banco({"respostas": []}, curriculo)
            self.atender(banco, avaliar)
            self.assertEqual((banco.fim["situacao"], banco.fim["erro"]), ("erro", texto))

    def test_espera_entre_buscas_renova_a_entrada_e_aguenta_queda(self):
        hora, entradas, vistos = [0], [], []
        def dormir(s): hora[0] += s
        def entrar():
            entradas.append(hora[0])
            if len(entradas) == 1: raise OSError("sem rede")
            return "banco"
        with contextlib.redirect_stdout(io.StringIO()):
            esperar_atendendo(7200, entrar, vistos.append, lambda: hora[0], dormir)
        self.assertEqual(len(entradas), 4)  # a queda, a volta e duas renovações
        self.assertGreater(len(vistos), 700)


class Comparacao(unittest.TestCase):
    def test_pontua_os_defeitos_plantados(self):
        boa = avaliador.conferir(resposta(5, [("resumo.0", "Analista de QA."), ("experiencias.0.itens.0", "Execução de testes no sistema de pedidos")], ["experiencias.1"]), FRACO["curriculo"])
        self.assertEqual(avaliador.pontuar(FRACO, boa), (6, 6))
        ruim = avaliador.conferir(resposta(10, [("resumo.0", "Analista com 12 anos de Kubernetes")]), FRACO["curriculo"])
        self.assertEqual(avaliador.pontuar(FRACO, ruim), (2, 6))

    def test_para_no_teto_de_gasto(self):
        api, avisos = Api(resposta()), []
        avaliador.comparar([FRACO, FORTE, OUTRA_AREA], [("claude-opus-5-6", "medium")], "k", teto=0.05, avisar=avisos.append, enviar=api)
        self.assertEqual(len(api.pedidos), 2)  # US$ 0,044 cada
        self.assertIn("Parei no teto", avisos[-1])


class Ia(unittest.TestCase):
    def pedir(self, api, **k):
        return ia.perguntar("i", "t", {}, chave="k", enviar=api, pausa=0, **k)

    def test_custo_por_modelo(self):
        for modelo, custo in (("claude-haiku-5-5", 0.0011), ("claude-sonnet-5-6", 0.022), ("claude-opus-5-6", 0.044)):
            self.assertAlmostEqual(self.pedir(Api({"a": 1}), modelo=modelo)[1]["custo"], custo)

    def test_resposta_incompleta_e_erro_mas_conta_no_custo(self):
        for parada in ("refusal", "max_tokens", "schema_enforcement_failed"):
            with self.assertRaises(ia.ErroIA) as e:
                self.pedir(Api({}, parada=parada))
            self.assertGreater(e.exception.custo, 0)

    def test_tenta_de_novo_so_quando_adianta(self):
        erro = lambda codigo: HTTPError("u", codigo, "", {}, None)
        api = Api(erro(529), erro(429), {"a": 1})
        self.assertEqual(self.pedir(api)[0], {"a": 1})
        api = Api(erro(401))
        with self.assertRaisesRegex(ia.ErroIA, "chave"):
            self.pedir(api)
        self.assertEqual(len(api.pedidos), 1)

    def test_acha_a_chave_no_arquivo_so_se_houver_uma(self):
        uma, outra = "sk-" + "ant-" + "a1_-" * 8, "sk-" + "ant-" + "b" * 30
        with tempfile.TemporaryDirectory() as pasta:
            arquivo = Path(pasta) / "chave.txt"
            for texto, codigo, esperado in ((f"Chave: {uma}\r\n", "utf-8-sig", uma), (uma, "utf-16", uma), (f"{uma}\n{outra}", "utf-8", ""), ("nada", "utf-8", "")):
                arquivo.write_text(texto, encoding=codigo)
                self.assertEqual(configurar.chave_do_arquivo(arquivo), esperado)

    def test_chave_so_e_salva_se_funcionar(self):
        def recusa(*_): raise ia.ErroIA("A chave da API não foi aceita.")
        with tempfile.TemporaryDirectory() as pasta:
            pasta, avisos = Path(pasta), []
            self.assertFalse(configurar.configurar_ia(pasta, avisos.append, lambda _: "segredo", recusa))
            self.assertEqual(ia.ler_chave(pasta, {}), "")
            self.assertTrue(configurar.configurar_ia(pasta, avisos.append, lambda _: " segredo ", lambda *_: 1))
            self.assertEqual(ia.ler_chave(pasta, {}), "segredo")
            self.assertNotIn("segredo", " ".join(avisos))


if __name__ == "__main__":
    unittest.main()
