"""O bot de candidatura: o que ele escreve, o que deixa para a pessoa e o que nunca faz. Sem rede."""
import re
import tempfile
import unittest
from pathlib import Path

from robo import candidatura as c, navegador

CURRICULO = {"nome": "Pessoa Exemplo da Silva", "contato": ["Brasil", "pessoa@exemplo.com", "linkedin.com/in/pessoa-exemplo"],
             "experiencias": [{"empresa": "Empresa Um", "periodo": "2022 - Atual"}, {"empresa": "Empresa Dois", "periodo": "2019 - 2022"}]}
EXTRAS = {"dados": {"telefone": "+55 81 90000-0000", "cidade": "Recife, PE", "github": ""},
          "perguntas": {"Como nos conheceu?": "linkedin", "Tem CNPJ?": "Sim", "Você precisa de visto?": "No", "Vazia?": " "}}
BLOQUEIO = [{"nome": "Acme", "contem": ["acme"]}]


def campo(rotulo, tipo="texto", opcoes=(), obrigatorio=True):
    return {"n": 0, "rotulo": rotulo, "tipo": tipo, "opcoes": list(opcoes), "obrigatorio": obrigatorio, "valor": ""}


def responder(*campos, extras=EXTRAS, curriculo=CURRICULO):
    return [v for _, v, _ in c.decidir(campos, c.dados_da_pessoa(curriculo, extras), c.respostas_prontas(extras))]


class Decisoes(unittest.TestCase):
    def test_dados_do_curriculo(self):
        dados = c.dados_da_pessoa(CURRICULO)
        self.assertEqual(dados, {"nome": "Pessoa Exemplo da Silva", "primeiro_nome": "Pessoa", "sobrenome": "Exemplo da Silva", "pais": "Brasil",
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
        extras = {"perguntas": {"Li e concordo": "Li e concordo"}}
        self.assertEqual(responder(campo("Li e concordo", "aceite", ["Li e concordo"]), extras=extras), [None])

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
        extras = {"perguntas": {"Pretensão": "a combinar", "Anos": "6"}}
        self.assertEqual(responder(campo("Pretensão", "numero"), campo("Anos", "numero"), extras=extras), [None, "6"])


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
                feitos, faltam = navegador.preencher(quadro, c.dados_da_pessoa(CURRICULO, EXTRAS), c.respostas_prontas(EXTRAS), pdf, espera=2, leitura=0.2)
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


if __name__ == "__main__":
    unittest.main()
