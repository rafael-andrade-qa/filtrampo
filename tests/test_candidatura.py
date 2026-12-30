"""O bot de candidatura: o que ele escreve, o que deixa para a pessoa e o que nunca faz. Sem rede."""
import contextlib
import functools
import http.server
import io
import json
import re
import tempfile
import threading
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

from robo import candidatura as c, navegador
from robo.__main__ import atender_candidatura, candidatar
from robo.banco import Banco, ErroBanco

CURRICULO = {"nome": "Pessoa Exemplo da Silva", "contato": ["Brasil", "pessoa@exemplo.com", "linkedin.com/in/pessoa-exemplo"],
             "experiencias": [{"empresa": "Empresa Um", "periodo": "2022 - Atual"}, {"empresa": "Empresa Dois", "periodo": "2019 - 2022"}]}
RESPOSTAS = {"dado:telefone": "+55 81 90000-0000", "dado:cidade": "Recife, PE", "dado:github": "",
             "como nos conheceu": "linkedin", "tem cnpj": "Sim", "voce precisa de visto": "No", "vazia": " "}
BLOQUEIO = [{"nome": "Acme", "contem": ["acme"]}]


class Quieto(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def no_app(teste, codigo, dado):
    """Roda uma função do app (docs/) no navegador de verdade e devolve o resultado."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as pasta, \
            http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quieto, directory=Path(__file__).parents[1] / "docs")) as servidor:
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        try:
            with navegador.Janela(Path(pasta) / "perfil", visivel=False) as janela:
                return janela.abrir(f"http://127.0.0.1:{servidor.server_port}/config.js").evaluate(codigo, dado)
        except navegador.SemNavegador as erro:
            teste.skipTest(str(erro))
        finally:
            servidor.shutdown()


def campo(rotulo,tipo="texto", opcoes=(), obrigatorio=True):
    return {"n": 0, "rotulo": rotulo, "tipo": tipo, "opcoes": list(opcoes), "obrigatorio": obrigatorio, "valor": ""}


def responder(*campos, respostas=RESPOSTAS, vaga=None, anos=None):
    return [v for _, v, _ in c.decidir(campos, c.dados_da_pessoa(CURRICULO, respostas, vaga, anos), c.respostas_prontas(respostas))]


class Decisoes(unittest.TestCase):
    def test_dados_do_curriculo(self):
        dados = c.dados_da_pessoa(CURRICULO)
        self.assertEqual({k: v for k, v in dados.items() if v}, {"nome": "Pessoa Exemplo da Silva", "primeiro_nome": "Pessoa", "sobrenome": "Exemplo da Silva", "pais": "Brasil",
                                 "email": "pessoa@exemplo.com", "linkedin": "https://linkedin.com/in/pessoa-exemplo", "empresa_atual": "Empresa Um"})

    def test_dois_empregos_atuais_quem_escolhe_e_a_pessoa(self):
        dois = dict(CURRICULO, experiencias=[{"empresa": e, "periodo": "2022 - atual"} for e in ("A", "B")])
        self.assertNotIn("empresa_atual", c.dados_da_pessoa(dois))

    def test_nome_inteiro_ou_dividido(self):
        self.assertEqual(responder(campo("Full name ✱")), ["Pessoa Exemplo da Silva"])
        self.assertEqual(responder(campo("Nome*"), campo("Sobrenome*")), ["Pessoa", "Exemplo da Silva"])

    def test_campo_parecido_fica_em_branco(self):
        for rotulo in ("Nome completo da mãe", "Nome da empresa", "Nome social", "Cargo", "Telefone de emergência", "E-mail de quem indicou",
                       "Você conheceu a vaga pelo LinkedIn?", "Em qual cidade você quer trabalhar?", "CPF", "Qual sua pretensão salarial?", "Pronouns"):
            self.assertEqual(responder(campo(rotulo)), [None], rotulo)

    def test_perguntas_pessoais_e_aceites_nunca_sao_adivinhados(self):
        self.assertEqual(responder(campo("Qual é a sua raça/etnia?", "busca"), campo("Gênero", "escolha", ["Homem", "Mulher"]),
                                   campo("Você é PCD?", "lista", ["Sim", "Não"])), [None] * 3)
        self.assertEqual(responder(campo("Li e concordo", "aceite", ["Li e concordo"]), respostas={"li e concordo": "Li e concordo"}), [None])

    def test_resposta_pronta_precisa_da_opcao_igual(self):
        self.assertEqual(responder(campo("Como nos conheceu?", "escolha", ["LinkedIn", "Indicação"])), ["LinkedIn"])
        self.assertEqual(responder(campo("Tem CNPJ?", "lista", ["Sim, ativo", "Sim, inativo"])), [None])
        self.assertEqual(responder(campo("Vazia?")), [None])

    def test_so_um_curriculo_e_nunca_no_lugar_do_laudo(self):
        self.assertEqual(responder(campo("Carta de apresentação", "arquivo"), campo("Anexe seu laudo", "arquivo"), campo("Resume/CV", "arquivo"),
                                   campo("CV em inglês", "arquivo")), [None, None, "curriculo", None])

    def test_cidade_e_pais_sem_duvida(self):
        lista = ["Recife, Pernambuco, Brazil", "Recife, Paraíba, Brazil", "Recifes, Pernambuco"]
        self.assertEqual(c.opcao_do_lugar("cidade", "Recife, PE", lista), lista[0])
        self.assertIsNone(c.opcao_do_lugar("cidade", "Recife", lista))
        self.assertEqual(c.opcao_do_lugar("pais", "Brasil", ["British Indian Ocean Territory +246", "Brazil +55"]), "Brazil +55")

    def test_numero_so_aceita_numero(self):
        self.assertEqual(responder(campo("Pretensão", "numero"), campo("Anos", "numero"), respostas={"pretensao": "a combinar", "anos": "6"}), [None, "6"])

    def test_pretensao_depende_do_contrato(self):
        valores = {"dado:pretensao_pj": "9000", "dado:pretensao_clt": "7000"}
        pergunta, numero = campo("Qual é a sua pretensão salarial (R$)?"), campo("Pretensão salarial", "numero")
        self.assertEqual(responder(pergunta, numero, respostas=valores, vaga={"contrato": "PJ"}), ["R$ 9.000", "9000"])
        self.assertEqual(responder(pergunta, respostas=valores, vaga={"contrato": "CLT"}), ["R$ 7.000"])
        self.assertEqual(responder(campo("Pretensão salarial CLT"), respostas=valores, vaga={"contrato": "PJ"}), ["R$ 7.000"])
        for contrato in ("CLT/PJ", None):
            self.assertEqual(responder(pergunta, numero, respostas=valores, vaga={"contrato": contrato}), ["R$ 7.000", "7000"], "sem saber o contrato, vale o menor")
        self.assertEqual(responder(pergunta, vaga={}), [None])
        for outra in ("What is your salary expectation?", "Pretensão salarial anual", "Pretensão salarial em dólar"):
            self.assertEqual(responder(campo(outra), respostas=valores, vaga={"contrato": "PJ"}), [None], outra)

    def test_ingles_na_lingua_do_formulario(self):
        def nivel(rotulo, tipo, opcoes=(), resposta="Intermediário"):
            return responder(campo(rotulo, tipo, opcoes), respostas={"dado:ingles": resposta})[0]
        self.assertEqual(nivel("Qual seu nível de fluência na língua inglesa?", "lista", ["Básico", "Intermediário", "Avançado"]), "Intermediário")
        self.assertEqual(nivel("Level of English", "escolha", ["Basic", "Intermediate: I can read", "Advanced"]), "Intermediate: I can read")
        self.assertIsNone(nivel("Level of English", "lista", ["Intermediate. Low", "Intermediate. High"]))
        self.assertIsNone(nivel("Level of Spanish", "lista", ["Intermediate"]))
        self.assertIsNone(nivel("Você tem inglês avançado?", "escolha", ["Sim", "Não"]))

    def test_origem_vem_da_vaga_e_anos_das_perguntas(self):
        onde = campo("Onde você tomou conhecimento sobre esta vaga?", "escolha", ["LinkedIn", "Indicação"])
        self.assertEqual(responder(onde, vaga={"canal": "LinkedIn"}), ["LinkedIn"])
        self.assertEqual(responder(onde, vaga={"canal": "Himalayas"}), [None])
        anos = {"Cypress": 3, "CI/CD": 0}
        self.assertEqual(responder(campo("Há quantos anos trabalha com Cypress?"), campo("How many years of experience do you have with CI/CD?", "numero"),
                                   campo("Há quantos anos trabalha com Java?"), anos=anos), ["3", "0", None])


class BancoDeRespostas(unittest.TestCase):
    VAGA = {"empresa": "Boa Tecnologia", "contrato": "PJ"}

    def perguntar(self, *campos, respostas=None, vaga=VAGA):
        return c.para_perguntar(campos, vaga, c.dados_da_pessoa(CURRICULO, respostas, vaga))

    def test_so_vira_pergunta_o_que_serve_para_outras_vagas(self):
        serve = ["Você possui CNPJ ativo?", "Você tem disponibilidade para viajar?", "Você possui curso superior completo?", "Level of Spanish"]
        self.assertEqual([p["pergunta"] for p in self.perguntar(*map(campo, serve))], serve)
        for rotulo in ("Qual é a sua raça/etnia?", "Você é uma pessoa com deficiência?", "Qual é o seu CPF?", "Ano de nascimento:", "Nome completo da mãe:",
                       "Qual é a sua orientação sexual?", "Qual é o seu endereço completo com CEP?", "How do you self-declare your color/race?",
                       "Você tem alguma necessidade de acessibilidade?", "Você conhece alguém que trabalha no Inter?", "Por que você quer trabalhar com testes?",
                       "Have you previously worked at our company?", "Se sim, qual o nome completo?", "If the previous answer is Yes, which one?",
                       "Você já usou a Boa em casa?", "Concordo que os dados pessoais serão coletados", "What is your salary expectation?", "Cargo", "Mês da data de início",
                       "Você tem disponibilidade para o modelo híbrido?", "Você pode atuar de forma híbrida em São Paulo?", "Your Work Authorization Status",
                       "Caso ocorra a abertura de algum CNPJ, avise a pessoa recrutadora.", "Você está autorizado a trabalhar no país onde a vaga está?"):
            self.assertEqual(self.perguntar(campo(rotulo)), [], rotulo)

    def test_opcional_aceite_arquivo_e_varias_ficam_no_site(self):
        self.assertEqual(self.perguntar(campo("Você possui CNPJ ativo?", obrigatorio=False), campo("Quais ferramentas você já usou?", "varias", ["A", "B"]),
                                        campo("Li tudo com atenção", "aceite"), campo("Anexe seu certificado", "arquivo")), [])

    def test_a_mesma_pergunta_nao_e_feita_duas_vezes(self):
        jeitos = [campo("Você possui CNPJ ativo? *"), campo("voce possui cnpj ativo"), campo("Phone"), campo("Telefone celular"), campo("Pretensão salarial")]
        self.assertEqual([p["chave"] for p in self.perguntar(*jeitos)], ["voce possui cnpj ativo", "dado:telefone", "dado:pretensao_pj"])
        self.assertEqual(self.perguntar(campo("Phone"), respostas={"dado:telefone": "81 90000-0000"}), [])
        self.assertEqual(responder(jeitos[0], respostas={"voce possui cnpj ativo": "Sim"}), ["Sim"])

    def test_formato_que_o_app_recebe(self):
        escolha, livre = self.perguntar(campo("Você possui CNPJ ativo?", "lista", ["Sim", "Não"]), campo("Conte sobre um teste difícil", "longo"))
        self.assertEqual((escolha["tipo"], escolha["opcoes"], livre["tipo"], livre["opcoes"]), ("escolha", ["Sim", "Não"], "longo", []))
        self.assertEqual(self.perguntar(campo("Qual ferramenta você prefere?", "lista", list(map(str, range(60)))))[0]["opcoes"], [])

    def test_aprende_com_o_que_a_pessoa_respondeu_no_site(self):
        campos = [campo("Você possui CNPJ ativo?"), campo("Phone"), campo("Pretensão salarial"), campo("Level of English", "lista", ["Basic", "Advanced"])]
        dados = c.dados_da_pessoa(CURRICULO, None, self.VAGA)
        pedidas = c.para_perguntar(campos, self.VAGA, dados)
        valores = ["Sim", "81 90000-0000", "R$ 9.000,00", "Advanced"]
        escritos = [dict(k, valor=v) for k, v in zip(campos, valores)] + [dict(campo("CPF"), valor="000"), dict(campo("Você tem disponibilidade para viajar?"), valor="Sim")]
        self.assertEqual(c.aprendidas(pedidas, escritos, self.VAGA, dados),
                         {"voce possui cnpj ativo": "Sim", "dado:telefone": "81 90000-0000", "dado:pretensao_pj": "9000", "dado:ingles": "Avançado"})
        self.assertEqual(c.aprendidas(pedidas, [dict(campos[2], valor="R$ 120.000,00 por ano")], self.VAGA, dados), {})

    def test_niveis_de_ingles_iguais_no_app_e_no_bot(self):
        app = (Path(__file__).parent.parent / "docs" / "respostas.js").read_text(encoding="utf-8")
        self.assertEqual(tuple(re.findall(r'"([^"]+)"', re.search(r"INGLES = \[(.*?)\]", app).group(1))), c.NIVEIS_DE_INGLES)
        self.assertLessEqual(set(re.findall(r'"dado:(\w+)"', app)), set(c._DO_APP))


class JaInformado(unittest.TestCase):
    """O que o cadastro e o currículo já dizem não é perguntado de novo."""
    CONFIG = {"niveis": ["pleno", "senior"], "ingles": "nao", "cidade": "Recife, PE", "bloqueio": [],
              "pisos": {"pleno": {"PJ": 7000, "CLT": 5000}, "senior": {"PJ": 9000, "CLT": 0}}}

    def dados(self, titulo="QA", respostas=None, curriculo=CURRICULO, contrato="PJ", **troca):
        return c.dados_da_pessoa(curriculo, respostas, {"titulo": titulo, "contrato": contrato}, None, dict(self.CONFIG, **troca))

    def test_pretensao_e_o_salario_minimo_do_nivel_da_vaga(self):
        for titulo, pj in (("QA Pleno", "7000"), ("QA Sênior", "9000"), ("Analista de Testes", "9000")):
            dados = self.dados(titulo)
            self.assertEqual((dados["pretensao_pj"], dados["pretensao_clt"]), (pj, "5000"), titulo)
        self.assertEqual(self.dados("QA Pleno", {"dado:pretensao_pj": "8000"})["pretensao_pj"], "8000", "o que ela escreveu vale mais")
        self.assertNotIn("pretensao_pj", self.dados(pisos={}))

    def test_ingles_do_curriculo_vale_mais_que_o_do_cadastro(self):
        self.assertEqual(self.dados()["ingles"], "Não falo")
        for texto, nivel in (("Idiomas: Inglês avançado", "Avançado"), ("Inglês (Básico)", "Básico"), ("Inglês - nível intermediário", "Intermediário"), ("Inglês instrumental", "Não falo")):
            self.assertEqual(self.dados(curriculo=dict(CURRICULO, formacao=[texto]))["ingles"], nivel, texto)
        self.assertEqual(self.dados(respostas={"dado:ingles": "Fluente"})["ingles"], "Fluente")

    def test_responde_o_formulario_e_nao_pergunta_no_app(self):
        dados, vaga = self.dados("QA Pleno"), {"empresa": "Boa"}
        campos = [campo("Pretensão salarial"), campo("Nível de inglês", "lista", ["Não falo inglês", "Avançado"]), campo("Cidade")]
        self.assertEqual([v for _, v, _ in c.decidir(campos, dados, {})], ["R$ 7.000", "Não falo inglês", "Recife, PE"])
        self.assertEqual(c.para_perguntar(campos, vaga, dados), [])

    def test_app_e_bot_chegam_ao_mesmo(self):
        casos = [(dict(self.CONFIG), {}), (dict(self.CONFIG, ingles="le", cidade="Recife"), {"contato": ["(81) 90000-0000", "Olinda, PE", "github.com/pessoa"]}),
                 (dict(self.CONFIG, ingles="conversa", pisos={"pleno": {"PJ": 500, "CLT": 6000}}), {"formacao": ["Idiomas: Inglês (Básico)"]}), (dict(self.CONFIG, ingles="nao", pisos={}), {"competencias": ["Inglês fluente"]})]
        do_app = no_app(self, "async (casos) => { const m = await import('/dados.js'); return casos.map((x) => m.jaInformado(x)); }", [{**config, **cv} for config, cv in casos])
        for (config, cv), app in zip(casos, do_app):
            bot = c.dados_da_pessoa({**CURRICULO, "contato": [], **cv}, None, {"titulo": "QA"}, None, config)
            self.assertEqual({k.removeprefix("dado:"): str(max(v.values())) if isinstance(v, dict) else v for k, v in app.items()},
                             {k: v for k, v in bot.items() if v and k in ("telefone", "cidade", "github", "ingles", "pretensao_pj", "pretensao_clt")})


class Marcadas(unittest.TestCase):
    def test_so_comeca_marcada_nota_alta_lida_e_sem_alerta_grave(self):
        base = {"status": "nova", "nota": 4, "preliminar": False, "avisos": [{"grave": False, "texto": "Salário não informado."}]}
        casos = [base, {**base, "nota": 3.9}, {**base, "nota": None}, {**base, "preliminar": True}, {**base, "status": "descartada"},
                 {**base, "avisos": [{"grave": True, "texto": "x"}]}]
        self.assertEqual(no_app(self, "async (v) => (await import('/dados.js')).confiavel && v.map((await import('/dados.js')).confiavel)", casos),
                         [True, False, False, False, False, False])


class Metricas(unittest.TestCase):
    def test_conta_envios_respostas_e_entrevistas_por_grupo(self):
        dia = "2026-12-28T15:00:00Z"
        vagas = [{"canal": "LinkedIn", "nota": 4.5, "status": "enviada", "enviada_em": dia, "curriculo_em": dia},
                 {"canal": "LinkedIn", "nota": 4.4, "status": "em_analise", "enviada_em": dia, "curriculo_em": dia},
                 {"canal": "Site da empresa", "nota": None, "status": "encerrada", "enviada_em": dia, "respondida_em": dia, "entrevista_em": dia, "curriculo_em": "2026-12-30T15:00:00Z"},
                 {"canal": "GitHub", "nota": 2, "status": "encerrada", "enviada_em": dia},
                 {"canal": "GitHub", "nota": 5, "status": "aprovada"}]
        r = no_app(self, """async (vagas) => { const m = await import('/metricas.js');
            return Object.fromEntries(Object.keys(m.VISOES).map((v) => [v, m.contar(vagas, v).map((g) => [g.nome, g.envios, g.respostas, g.entrevistas])])); }""", vagas)
        self.assertEqual(r["site"], [["LinkedIn", 2, 1, 0], ["GitHub", 1, 0, 0], ["Site da empresa", 1, 1, 1]])
        self.assertEqual(r["nota"], [["4,5 ou mais", 1, 0, 0], ["4 a 4,4", 1, 1, 0], ["Menos de 3", 1, 0, 0], ["Sem nota", 1, 1, 1]])
        self.assertEqual(r["curriculo"], [["30/12/26", 1, 1, 1], ["28/12/26", 2, 1, 0], ["Sem registro", 1, 0, 0]])


class Travas(unittest.TestCase):
    VAGA = {"titulo": "QA", "empresa": "Empresa Boa", "link": "https://jobs.lever.co/boa/123", "chave": "abc", "descricao": ""}

    def test_bloqueada_pelo_nome_pelo_endereco_e_pelo_texto(self):
        self.assertIsNone(c.impedimento(self.VAGA, BLOQUEIO, []))
        for troca in ({"empresa": "Acme Brasil"}, {"link": "https://jobs.lever.co/acme/1"}, {"descricao": "Projeto no cliente Acme."},
                      {"link": "https://boards.greenhouse.io/embed/job_app?for=acme&token=1"}):
            self.assertIn("bloqueada", c.impedimento(dict(self.VAGA, **troca), BLOQUEIO, []))

    def test_repetida_so_conta_se_foi_enviada(self):
        feita = {"link": "https://outro", "chave": "abc", "enviada_em": None}
        self.assertIsNone(c.impedimento(self.VAGA, BLOQUEIO, [feita]))
        self.assertIn("já se candidatou", c.impedimento(self.VAGA, BLOQUEIO, [dict(feita, enviada_em="2026-12-28")]))

    def test_so_os_sites_conhecidos(self):
        self.assertEqual(c.site_do_formulario("https://job-boards.greenhouse.io/x/jobs/1"), "Greenhouse")
        for fora in ("https://greenhouse.io.golpe.com/x", "http://jobs.lever.co/x", "https://meulever.co/x", "https://himalayas.app/x", ""):
            self.assertIsNone(c.site_do_formulario(fora), fora)

    def test_endereco_do_formulario(self):
        self.assertEqual(c.endereco_do_formulario("https://jobs.lever.co/x/1?lever-source=y"), "https://jobs.lever.co/x/1/apply")
        self.assertEqual(c.endereco_do_formulario("https://jobs.ashbyhq.com/x/1/application"), "https://jobs.ashbyhq.com/x/1/application")

    def test_registro_guarda_o_que_foi_escrito(self):
        with tempfile.TemporaryDirectory() as pasta:
            c.registrar(pasta, self.VAGA, [(campo("Nome"), "Pessoa")], [campo("CPF")], "cv.pdf")
            feito, = c.registros(pasta)
            self.assertEqual((feito["respostas"], feito["enviada_em"]), ([{"pergunta": "Nome", "resposta": "Pessoa"}], None))
            c.registrar(pasta, self.VAGA, [], [], "cv.pdf", enviada=True)
            self.assertTrue(c.registros(pasta)[0]["enviada_em"])
            self.assertEqual(len(c.registros(pasta)), 1)

    def test_o_modulo_nao_tem_como_enviar(self):
        """Nada no código aperta Enter nem procura o botão de enviar."""
        fonte = Path(navegador.__file__).read_text(encoding="utf-8")
        self.assertNotRegex(fonte, r"press\(\s*[\"']Enter|requestSubmit|\.submit\(")
        self.assertEqual(set(re.findall(r"\.press\(\"(\w+)\"\)", fonte)), {"Escape"})


class PedidoDoApp(unittest.TestCase):
    """O botão Candidatar: o app pede, o computador atende e conta em que ponto está."""
    class Banco:
        def __init__(self, id_="v1", status="aprovada", curriculo=CURRICULO):
            self.id, self.status, self.curriculo, self.ditas = id_, status, curriculo, []
        def pegar_candidatura(self): return self.id
        def cadastro(self): return {"curriculo": self.curriculo, "habilidades": [], "bloqueio": BLOQUEIO}, []
        def vagas(self): return [{"id": "v1", "status": self.status, "titulo": "QA", "empresa": "Empresa Boa", "link": "https://example.com/v", "chave": "abc", "descricao": "Testes"}]
        def situar_candidatura(self, id_, **campos): self.ditas.append((id_, campos["situacao"], campos["faltam"], campos["recado"]))
        def respostas(self): return {}
        def respostas_prontas(self): return {}

    def atender(self, banco, fazer, pasta="."):
        with contextlib.redirect_stdout(io.StringIO()):
            return atender_candidatura(banco, {}, {}, None, Path(pasta), fazer)

    def test_conta_cada_passo_e_espera_a_pessoa_chegar(self):
        visto = {}
        def fazer(banco, original, perfil, config, vaga, privado, contar, espera):
            visto.update(vaga=vaga["id"], espera=espera, bloqueio=config["bloqueio"])
            contar("conferir", 2)
            contar("enviada")
        banco = self.Banco()
        self.assertTrue(self.atender(banco, fazer))
        self.assertEqual(banco.ditas, [("v1", "conferir", 2, None), ("v1", "enviada", 0, None)])
        self.assertEqual((visto["vaga"], visto["espera"], bool(visto["bloqueio"])), ("v1", float("inf"), True))

    def test_sem_pedido_nao_abre_nada(self):
        self.assertFalse(self.atender(self.Banco(None), self.fail))

    def test_o_que_impede_aparece_no_app(self):
        def falha(*_): raise OSError("segredo interno")
        def fechou(*_): raise c.Parou("A janela foi fechada.")
        for banco, fazer, dito in ((self.Banco(status="enviada"), self.fail, ("parou", "A vaga não está mais em Para enviar.")),
                                   (self.Banco(curriculo=None), self.fail, ("parou", "Falta o currículo no Perfil.")),
                                   (self.Banco(), fechou, ("parou", "A janela foi fechada.")),
                                   (self.Banco(), falha, ("erro", "A janela fechou ou a página falhou."))):
            self.assertTrue(self.atender(banco, fazer))
            self.assertEqual([(s, r) for _, s, _, r in banco.ditas], [dito])

    def test_bloqueio_e_repetida_param_antes_de_abrir_o_navegador(self):
        abrir, navegador.Janela = navegador.Janela, self.fail
        try:
            with tempfile.TemporaryDirectory() as pasta:
                banco = self.Banco()
                vaga = dict(banco.vagas()[0], empresa="Acme")
                banco.vagas = lambda: [vaga]
                self.atender(banco, candidatar, pasta)
                vaga["empresa"] = "Empresa Boa"
                c.registrar(Path(pasta) / "candidaturas", vaga, [], [], "x.pdf", enviada=True)
                self.atender(banco, candidatar, pasta)
        finally:
            navegador.Janela = abrir
        self.assertEqual([(s, r) for _, s, _, r in banco.ditas], [("parou", "Parei: empresa bloqueada no seu cadastro."), ("parou", "Parei: você já se candidatou a esta vaga.")])

    def test_situacoes_iguais_no_banco_no_robo_e_no_app(self):
        raiz = Path(__file__).resolve().parents[1]
        ler = lambda *p: raiz.joinpath(*p).read_text(encoding="utf-8")
        aceitas = set(re.findall(r"'(\w+)'", re.search(r"situacao in \(([^)]*)\)", ler("supabase", "candidaturas.sql"))[1]))
        contadas = set(re.findall(r'contar\("(\w+)"', ler("robo", "__main__.py")))
        self.assertLessEqual(contadas, aceitas)
        no_app = set(re.findall(r"(\w+): ", re.search(r"const RESUMO = \{(.*)\};", ler("docs", "app.js"))[1]))
        self.assertEqual(no_app, aceitas - {"enviada", "parou", "erro"})


class EntradaVencida(unittest.TestCase):
    def test_entra_de_novo_uma_vez_e_repete_o_pedido(self):
        pedidos, vencida = [], [True]
        def responder_(pedido, timeout):
            pedidos.append((pedido.get_method(), pedido.full_url.split("/v1/")[1].split("?")[0], pedido.get_header("Authorization")))
            if "token" in pedido.full_url:
                return io.BytesIO(json.dumps({"access_token": f"t{len(pedidos)}"}).encode())
            if vencida[0]:
                vencida[0] = vencida[0] == "sempre" and "sempre"
                raise urllib.error.HTTPError(pedido.full_url, 401, "", {}, io.BytesIO(b"venceu"))
            return io.BytesIO(b"[]")
        with mock.patch("urllib.request.urlopen", responder_):
            banco = Banco("https://x.example", "publica", "pessoa@exemplo.com", "senha")
            self.assertIsNone(banco.pegar_candidatura())
            self.assertEqual([p[1:] for p in pedidos], [("token", None), ("candidaturas", "Bearer t1"), ("token", None), ("candidaturas", "Bearer t3")])
            vencida[0] = "sempre"
            with self.assertRaises(ErroBanco):
                banco.pegar_candidatura()


class NoNavegador(unittest.TestCase):
    def test_preenche_e_para(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as pasta:
            pdf = Path(pasta) / "curriculo-exemplo.pdf"
            pdf.write_bytes(b"%PDF-1.4\n%%EOF")
            try:
                janela = navegador.Janela(Path(pasta) / "perfil", visivel=False)
            except navegador.SemNavegador as erro:
                self.skipTest(str(erro))
            with janela:
                quadro = janela.abrir((Path(__file__).parent / "formulario.html").as_uri()).main_frame
                feitos, faltam = navegador.preencher(quadro, c.dados_da_pessoa(CURRICULO, RESPOSTAS), c.respostas_prontas(RESPOSTAS), pdf, espera=2, leitura=0.2)
                valor = lambda seletor: quadro.locator(seletor).input_value()
                self.assertEqual({k["rotulo"]: v for k, v in feitos}, {
                    "Currículo/CV": "curriculo-exemplo.pdf", "Nome": "Pessoa", "Sobrenome": "Exemplo da Silva", "Localização (Cidade)": "Recife, PE",
                    "Phone": "+55 81 90000-0000", "Como nos conheceu?": "LinkedIn", "Tem CNPJ?": "Sim",
                    "LinkedIn URL": "https://linkedin.com/in/pessoa-exemplo", "Você precisa de visto?": "No"})
                self.assertEqual((valor("#nome"), valor("#cidade"), valor("#mae"), valor("#raca")), ("Pessoa", "Recife, Pernambuco, Brazil", "", ""))
                self.assertEqual([k["rotulo"] for k in faltam if k["obrigatorio"]],
                                 ["Nome completo da mãe", "Qual é a sua raça/etnia?", "Li e concordo com a política de privacidade"])
                self.assertFalse(quadro.locator("#aceite").is_checked())
                self.assertIsNone(quadro.evaluate("window.enviou ?? null"), "nada pode ser enviado durante o preenchimento")
                # Depois de preencher, a trava sai: o botão volta a ser da pessoa.
                quadro.evaluate("document.querySelectorAll('[required]').forEach((e) => e.removeAttribute('required'))")
                quadro.locator("#enviar").click()
                self.assertEqual(quadro.evaluate("window.enviou ?? null"), 1)


class ComConta(unittest.TestCase):
    """Sólides e Gupy: a pessoa entra e avança; o bot só completa o que está vazio."""
    VAGA = "https://boa.vagas.solides.com.br/vaga/123"
    PERGUNTAS = "https://boa.gupy.io/candidates/applications/1/steps/2/form"

    def test_reconhece_os_dois_sites_e_a_empresa(self):
        self.assertEqual((c.site_com_conta(self.VAGA), c.site_com_conta(self.PERGUNTAS)), ("Sólides", "Gupy"))
        for fora in ("https://gupy.io.golpe.com/x", "http://boa.gupy.io/x", "https://minhagupy.io/x", ""):
            self.assertIsNone(c.site_com_conta(fora), fora)
        self.assertEqual([c.empresa_do_link(x) for x in (self.VAGA, self.PERGUNTAS, "https://perfil.vagas.solides.com.br/x", "https://portal.gupy.io/job/1")], ["boa", "boa", "", ""])

    def test_so_escreve_nas_paginas_da_candidatura(self):
        pre = [campo("CPF"), campo("Data de nascimento"), campo("Nome")]
        for endereco, campos, tipo in (
                (self.VAGA, pre, "pre"), (self.VAGA, [campo("Nome"), campo("E-mail")], None), (self.PERGUNTAS, [], "perguntas"),
                ("https://boa.gupy.io/candidates/applications/1/steps/2/curriculum", [], "perfil"), ("https://perfil.vagas.solides.com.br/x?vacancyId=123", [], "perfil"),
                ("https://auth.vagas.solides.com.br/sign-in", pre, None), ("https://boa.gupy.io/candidates/signin", [], None), ("https://example.com/vaga/1", pre, None)):
            self.assertEqual(c.pagina_da_conta(endereco, campos), tipo, endereco)

    def test_fora_da_pre_candidatura_nome_e_da_conta(self):
        dados = c.dados_da_pessoa(CURRICULO, RESPOSTAS)
        self.assertEqual(c.dados_na_conta("pre", dados), dados)
        outros = c.dados_na_conta("perfil", dados)
        self.assertNotIn("nome", outros)
        self.assertIn("linkedin", outros)

    def test_do_perfil_so_vira_resposta_pronta_o_que_e_pergunta(self):
        campos = [campo("Nome da instituição de ensino"), campo("Já usou Cypress em projeto?")]
        self.assertEqual(c.perguntas_da_pagina("perfil", campos), campos[1:])
        self.assertEqual(c.perguntas_da_pagina("perguntas", campos), campos)

    def test_so_conta_como_enviada_a_vaga_pedida(self):
        api, certo = "https://apigw.solides.com.br/applicants-v2/jobs/v4/applicants/apply-job", '{"vacancyId": 123}'
        self.assertTrue(c.confirma_envio("POST", api, 201, certo, self.VAGA))
        for metodo, endereco, status, corpo in (("POST", api, 400, certo), ("OPTIONS", api, 200, certo), ("POST", api, 201, '{"vacancyId": 9}'), ("POST", api, 201, "x"),
                                                ("POST", api.replace("apply-job", "pre-apply"), 201, certo), ("POST", "https://example.com/applicants/apply-job", 201, certo),
                                                ("PATCH", "https://private-api.gupy.io/selection-process/candidate/application/1/2/complete", 200, "")):
            self.assertFalse(c.confirma_envio(metodo, endereco, status, corpo, self.VAGA), (metodo, endereco, status))

    def test_avisos_cabem_no_app(self):
        self.assertEqual(set(c.AVISO_DA_CONTA), set(c.COM_CONTA.values()))
        for aviso in c.AVISO_DA_CONTA.values():
            self.assertLessEqual(len(aviso), 300)

    @contextlib.contextmanager
    def janela(self):
        """Um navegador sem rede: os endereços dos sites mostram as páginas fictícias. Guarda o que elas mandariam."""
        mandado, abrir = [], navegador.Janela
        def atender(rota):
            pedido = rota.request
            if pedido.method == "POST":
                mandado.append(json.loads(pedido.post_data))
                return rota.fulfill(status=201, body="{}")
            pagina = "inhire.html" if "inhire.app" in pedido.url else "gupy.html" if "gupy.io" in pedido.url else "outro_site.html" if "example.com" in pedido.url else "solides.html"
            rota.fulfill(content_type="text/html; charset=utf-8", body=Path(__file__).with_name(pagina).read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as pasta:
            try:
                janela = abrir(Path(pasta) / "perfil", visivel=False)
            except navegador.SemNavegador as erro:
                self.skipTest(str(erro))
            janela.contexto.route("**/*", atender)
            with mock.patch.object(navegador, "Janela", lambda *_: janela), contextlib.redirect_stdout(io.StringIO()):
                try:
                    yield janela, Path(pasta), mandado
                finally:
                    janela.fechar()

    def test_solides_do_pedido_ao_envio_pela_pessoa(self):
        banco, situacoes = mock.Mock(), []
        banco.respostas_prontas.return_value, banco.respostas.return_value = RESPOSTAS, {}
        vaga = {"id": "v1", "titulo": "QA", "empresa": "Empresa Boa", "link": self.VAGA, "chave": "abc", "descricao": "Testes"}
        with self.janela() as (janela, pasta, mandado):
            def contar(situacao, faltam=0, recado=None):
                situacoes.append((situacao, faltam))
                if situacao == "enviada":  # a pessoa fecha a janela
                    for pagina in janela.contexto.pages:
                        pagina.close()
            def pdf(_, destino):
                destino.parent.mkdir(parents=True, exist_ok=True)
                destino.write_bytes(b"%PDF-1.4\n%%EOF")
            with mock.patch("robo.curriculo.imprimir_pdf", pdf), mock.patch("robo.curriculo.em_html"), mock.patch("robo.curriculo.adaptar"):
                candidatar(banco, CURRICULO, {}, {"bloqueio": BLOQUEIO}, vaga, pasta, contar, float("inf"))
            feito, = c.registros(pasta / "candidaturas")
        self.assertEqual([m["visto"] for m in mandado], [{"nome": "Pessoa Exemplo da Silva", "email": "conta@exemplo.com", "celular": "(81) 90000-0000",
                                                          "cpf": "", "nascimento": "", "anexos": 1, "cliques": 0, "enviou": 0}])
        self.assertEqual(situacoes, [("abrir", 0), ("conferir", 2), ("enviada", 0)])
        self.assertTrue(feito["enviada_em"])
        banco.marcar_enviada.assert_called_once()

    def test_anuncio_do_himalayas_abre_no_navegador_da_pessoa(self):
        """O site recusa janela controlada por programa: a do bot nunca vai até lá, só recebe o endereço do formulário."""
        self.assertEqual([c.anuncio_fora(x) for x in ("https://himalayas.app/x", "https://br.linkedin.com/jobs/view/1", "https://jobs.lever.co/x", "https://himalayas.app.golpe.com/x")],
                         ["Himalayas", "LinkedIn", None, None])
        anuncio, banco, situacoes, visitas, erros = "https://himalayas.app/companies/boa/jobs/qa", mock.Mock(), [], [], []
        banco.respostas_prontas.return_value, banco.respostas.return_value = RESPOSTAS, {}
        vaga = {"id": "v1", "titulo": "QA <b>", "empresa": "Empresa Boa", "link": anuncio, "chave": "abc", "descricao": "Testes"}
        with self.janela() as (janela, pasta, _), mock.patch("webbrowser.open") as abriu:
            janela.contexto.on("request", lambda r: visitas.append(r.url))
            def contar(situacao, faltam=0, recado=None):
                situacoes.append((situacao, recado))
                pagina = janela.contexto.pages[0]
                if situacao == "abrir" and recado == c.AVISO_DO_ANUNCIO:  # a pessoa cola primeiro o anúncio, depois o formulário
                    self.assertIn("QA <b> · Empresa Boa", pagina.locator("main").inner_text())
                    for endereco in ("boa.gupy.io", anuncio, self.PERGUNTAS):
                        pagina.locator("input").fill(endereco)
                        pagina.locator("button").click()
                        erros.append(pagina.locator("#erro").inner_text() if endereco != self.PERGUNTAS else "")
                elif situacao == "conferir":
                    pagina.close()
            with mock.patch("robo.curriculo.imprimir_pdf"), mock.patch("robo.curriculo.em_html"), mock.patch("robo.curriculo.adaptar"), self.assertRaises(c.Parou):
                candidatar(banco, CURRICULO, {}, {"bloqueio": BLOQUEIO}, vaga, pasta, contar, float("inf"))
        abriu.assert_called_once_with(anuncio)
        self.assertFalse([u for u in visitas if "himalayas" in u])
        self.assertEqual([e.split(".")[0] for e in erros], ["Cole o endereço completo, começando com https://", "Esse ainda é o anúncio", ""])
        self.assertEqual([s for s, _ in situacoes], ["abrir", "abrir", "conferir"])

    def test_site_desconhecido_em_duas_etapas(self):
        paginas = []
        with self.janela() as (janela, pasta, _):
            pdf = pasta / "curriculo-exemplo.pdf"
            pdf.write_bytes(b"%PDF-1.4\n%%EOF")
            pagina = janela.abrir("https://vagas.example.com/vaga/1")
            self.assertIsNone(navegador.achar_formulario(janela.contexto))
            self.assertIsNotNone(navegador.achar_formulario(janela.contexto, geral=True))
            def contar(tipo, feitos, faltam):
                paginas.append((tipo, {k["rotulo"]: v for k, v in feitos}, [k["rotulo"] for k in faltam]))
                if tipo == "seguinte":
                    paginas.append(pagina.evaluate("[window.primeira, window.cliques]"))
                    pagina.close()
            enviou, _ = navegador.acompanhar(janela.contexto, "https://himalayas.app/x", c.dados_da_pessoa(CURRICULO, RESPOSTAS), {}, pdf, lambda _: None, contar, 1)
        self.assertFalse(enviou)
        self.assertEqual(paginas, [
            ("geral", {"Currículo": "curriculo-exemplo.pdf", "Nome completo": "Pessoa Exemplo da Silva", "E-mail": "pessoa@exemplo.com", "Telefone": "+55 81 90000-0000"}, ["CPF"]),
            ("seguinte", {"LinkedIn": "https://linkedin.com/in/pessoa-exemplo"}, ["Nome"]),
            [{"nome": "Pessoa Exemplo da Silva", "email": "pessoa@exemplo.com", "telefone": "+55 81 90000-0000", "cpf": "", "arquivo": "curriculo-exemplo.pdf"}, 0]])

    def test_inhire_telefone_curriculo_e_salario_com_centavos(self):
        with self.janela() as (janela, pasta, _):
            pdf = pasta / "curriculo-exemplo.pdf"
            pdf.write_bytes(b"%PDF-1.4\n%%EOF")
            pagina = janela.abrir("https://boa.inhire.app/vagas/1")
            quadro = navegador.achar_formulario(janela.contexto, geral=True)
            dados = dict(c.dados_da_pessoa(CURRICULO, RESPOSTAS), pretensao_clt="9000")
            # a cidade só aparece depois do país: vem na segunda leitura, como em acompanhar
            for anexo in (pdf, None):
                _, faltam = navegador.preencher(quadro, dados, {}, anexo, leitura=0, so_vazios=True)
                self.assertEqual(faltam, [])
            self.assertEqual(pagina.evaluate("[...document.querySelectorAll('input')].map((e) => e.files?.[0]?.name ?? e.value)"),
                             ["Pessoa Exemplo da Silva", "pessoa@exemplo.com", "+55 81 90000-0000", "curriculo-exemplo.pdf", "R$ 9.000,00",
                              "Brasil +55", "Brasil (BR)", "Recife - PE"])

    def test_pais_vem_da_cidade_so_quando_a_sigla_nao_deixa_duvida(self):
        pais = lambda **r: c.dados_da_pessoa({**CURRICULO, "contato": []}, {f"dado:{k}": v for k, v in r.items()}).get("pais")
        self.assertEqual((pais(cidade="Recife, PE"), pais(cidade="Boston, MA"), pais(cidade="Belém, PA", telefone="+55 91 90000-0000"), pais()),
                         ("Brasil", None, "Brasil", None))

    def test_pagina_com_senha_nao_e_candidatura(self):
        with self.janela() as (janela, *_):
            janela.abrir("https://vagas.example.com/entrar")
            self.assertIsNone(navegador.achar_formulario(janela.contexto, geral=True))
        self.assertFalse(c.outro_site("https://himalayas.app/signup"))
        self.assertIn("bloqueada", c.impedimento(dict(Travas.VAGA, link="https://carreiras.acme.com.br/vaga/1"), BLOQUEIO, []))

    def test_gupy_completa_as_perguntas_e_nao_afirma_envio(self):
        dados = c.dados_da_pessoa(CURRICULO, dict(RESPOSTAS, **{"dado:pretensao_pj": "9000"}))
        paginas, conferidas = [], []
        with self.janela() as (janela, _, mandado):
            pagina = janela.abrir(self.PERGUNTAS)
            def contar(tipo, feitos, faltam):
                paginas.append((tipo, {k["rotulo"]: v for k, v in feitos}, [k["rotulo"] for k in faltam]))
                paginas.append(pagina.evaluate("[document.getElementById('q3').value, window.cliques, window.enviou ?? 0]"))
                pagina.close()
            enviou, escritos = navegador.acompanhar(janela.contexto, self.PERGUNTAS, dados, c.respostas_prontas(RESPOSTAS), None, conferidas.append, contar, 1)
        self.assertFalse(enviou)
        self.assertEqual(paginas, [("perguntas", {"Qual sua pretensão salarial PJ?": "R$ 9.000", "Tem CNPJ?": "Sim"}, ["Nome", "Já usou Cypress em projeto?"]),
                                   ["https://linkedin.com/in/ja-estava", 0, 0]])
        self.assertEqual((conferidas, mandado), ([self.PERGUNTAS], []))

    def test_empresa_bloqueada_para_na_primeira_pagina(self):
        def conferir(_): raise c.Parou("bloqueada")
        with self.janela() as (janela, _, mandado):
            janela.abrir(self.PERGUNTAS)
            with self.assertRaises(c.Parou):
                navegador.acompanhar(janela.contexto, self.PERGUNTAS, {}, {}, None, conferir, self.fail, 1)


if __name__ == "__main__":
    unittest.main()
