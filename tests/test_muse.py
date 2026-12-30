"""O preenchimento híbrido: quem dirige, o pacote do Muse e as travas das respostas dele. Sem rede."""
import json
import tempfile
import unittest
from pathlib import Path

from robo import candidatura as c, muse

CURRICULO = {"nome": "Pessoa Exemplo da Silva", "titulo": "Analista de QA Pleno",
             "contato": ["Brasil", "pessoa@exemplo.com"],
             "resumo": ["Analista de QA com automação de testes."],
             "competencias": ["Cypress", "Testes de API"],
             "experiencias": [{"empresa": "Empresa Um", "cargo": "Analista de QA", "periodo": "2022 - Atual",
                               "texto": [], "itens": ["Automação de testes com Cypress"]}],
             "formacao": ["Tecnologia em Sistemas"]}
VAGA = {"titulo": "QA Pleno", "empresa": "Empresa Exemplo", "link": "https://example.com/vaga",
        "canal": "Site da empresa", "contrato": "PJ"}


def campo(n, rotulo, tipo="texto", opcoes=(), obrigatorio=True, valor=""):
    return {"n": n, "rotulo": rotulo, "tipo": tipo, "opcoes": list(opcoes),
            "obrigatorio": obrigatorio, "valor": valor}


class QuemDirige(unittest.TestCase):
    def test_formulario_conhecido_fica_com_o_bot(self):
        for link in ("https://boards.greenhouse.io/empresa/jobs/1", "https://jobs.lever.co/empresa/1",
                     "https://jobs.ashbyhq.com/empresa/1"):
            self.assertEqual(muse.quem_dirige(link)[0], muse.BOT, link)

    def test_anuncio_fora_conta_e_desconhecido_ficam_com_o_muse(self):
        for link in ("https://himalayas.app/jobs/1", "https://www.linkedin.com/jobs/view/1",
                     "https://empresa.gupy.io/jobs/1", "https://empresa.solides.com.br/vaga/1",
                     "https://carreiras.empresa-exemplo.com/vaga/1"):
            self.assertEqual(muse.quem_dirige(link)[0], muse.MUSE, link)

    def test_inhire_fica_com_o_bot_e_imitacao_nao(self):
        self.assertEqual(muse.quem_dirige("https://boa.inhire.app/vagas/1/qa-pleno")[0], muse.BOT)
        for link in ("https://inhire.app.example.com/vagas/1", "https://falsoinhire.app/vagas/1"):
            self.assertEqual(muse.quem_dirige(link)[0], muse.MUSE, link)

    def test_site_ja_resolvido_volta_para_o_bot(self):
        quem, _ = muse.quem_dirige("https://carreiras.empresa-exemplo.com/vaga/1", roteiro_conhecido=True)
        self.assertEqual(quem, muse.BOT)


class Pacote(unittest.TestCase):
    def test_pacote_leva_fatos_com_endereco_e_nada_sensivel(self):
        dados = dict(c.dados_da_pessoa(CURRICULO, {"dado:telefone": "+55 81 90000-0000"}),
                     cpf="000.000.000-00", senha="segredo")
        pacote = muse.montar_pacote(VAGA, CURRICULO, dados, {"tem cnpj": "Sim"})
        self.assertEqual(pacote["dados"]["telefone"], "+55 81 90000-0000")
        self.assertNotIn("cpf", pacote["dados"])
        self.assertNotIn("senha", pacote["dados"])
        self.assertIn({"id": "experiencias.0.itens.0", "texto": "Automação de testes com Cypress"}, pacote["fatos"])
        self.assertTrue(any("não enviar" in limite for limite in pacote["limites"]))


class Travas(unittest.TestCase):
    def conferir(self, campos, respostas):
        return muse.conferir_respostas(campos, respostas, CURRICULO)

    def test_resposta_com_fonte_e_opcao_exata_passa(self):
        campos = [campo(1, "Qual sua vivência com automação?", "longo"),
                  campo(2, "English level", "lista", ["Basic", "Intermediate", "Advanced"])]
        aceitas, recusadas, faltam = self.conferir(campos, [
            {"n": 1, "valor": "Automatizo testes com Cypress.", "fontes": ["experiencias.0.itens.0"]},
            {"n": 2, "valor": "Intermediate", "fontes": ["competencias.1"]}])
        self.assertEqual([a["n"] for a in aceitas], [1, 2])
        self.assertEqual([a["origem"] for a in aceitas], [muse.MUSE, muse.MUSE])
        self.assertEqual((recusadas, faltam), ([], []))

    def test_sem_fonte_opcao_inventada_e_fato_novo_sao_recusados(self):
        campos = [campo(1, "Qual sua vivência com automação?", "longo"),
                  campo(2, "English level", "lista", ["Basic", "Advanced"]),
                  campo(3, "Conte sobre um projeto", "longo")]
        aceitas, recusadas, faltam = self.conferir(campos, [
            {"n": 1, "valor": "Automatizo testes com Cypress.", "fontes": []},
            {"n": 2, "valor": "Intermediate", "fontes": ["competencias.1"]},
            {"n": 3, "valor": "Automatizo testes com Playwright desde 2019.", "fontes": ["experiencias.0.itens.0"]}])
        self.assertEqual(aceitas, [])
        self.assertEqual(len(recusadas), 3)
        self.assertEqual([f["n"] for f in faltam], [1, 2, 3])

    def test_campo_da_pessoa_sensivel_e_ja_preenchido_nao_sao_tocados(self):
        campos = [campo(1, "CPF"), campo(2, "Li e concordo", "aceite", ["Li e concordo"]),
                  campo(3, "Currículo", "arquivo"), campo(4, "Nome completo", valor="Pessoa Exemplo")]
        aceitas, recusadas, _ = self.conferir(campos, [
            {"n": n, "valor": "qualquer", "fontes": ["titulo"]} for n in (1, 2, 3, 4)])
        self.assertEqual(aceitas, [])
        self.assertEqual(len(recusadas), 4)

    def test_campo_que_nao_existe_e_recusado(self):
        aceitas, recusadas, _ = self.conferir([], [{"n": 9, "valor": "x", "fontes": ["titulo"]}])
        self.assertEqual((aceitas, len(recusadas)), ([], 1))


class AprendizadoEResumo(unittest.TestCase):
    def test_equivalencia_so_para_resposta_pronta_da_pessoa(self):
        aceitas = [{"rotulo": "Você possui CNPJ ativo?", "valor": "Sim"},
                   {"rotulo": "Por que quer trabalhar aqui?", "valor": "Sim"}]
        aprendidas = muse.equivalencias(aceitas, {"tem cnpj": "Sim"}, VAGA)
        self.assertEqual(aprendidas, {"voce possui cnpj ativo": "tem cnpj"})

    def test_roteiro_guarda_site_e_rotulos_sem_valores(self):
        roteiro = muse.roteiro_do_site("https://carreiras.empresa-exemplo.com/vaga/1",
                                       [{"rotulo": "Qual sua vivência com automação?"}])
        self.assertEqual(roteiro, {"site": "carreiras.empresa-exemplo.com",
                                   "campos": ["qual sua vivencia com automacao"]})

    def test_resumo_das_origens_e_medida_do_piloto(self):
        resumo = muse.resumo_das_origens([{"origem": "bot"}, {"origem": "muse"}, {"origem": "muse"}, {}])
        self.assertEqual(resumo, {"bot": 1, "muse": 2, "pessoa": 1})
        campos = [campo(1, "Nome", valor="Pessoa Exemplo"), campo(2, "CPF"), campo(3, "Aceite", "aceite")]
        self.assertEqual(muse.campos_obrigatorios_em_branco(campos), 1)


if __name__ == "__main__":
    unittest.main()


class LigacaoComOApp(unittest.TestCase):
    def test_hibrido_so_entra_se_a_pessoa_ligou(self):
        with tempfile.TemporaryDirectory() as pasta:
            self.assertFalse(muse.ativo(pasta))
            Path(pasta, "muse.json").write_text('{"ativo": true}', encoding="utf-8")
            self.assertTrue(muse.ativo(pasta))
            Path(pasta, "muse.json").write_text('{"ativo": false}', encoding="utf-8")
            self.assertFalse(muse.ativo(pasta))

    def test_aprendizado_e_roteiro_conhecido(self):
        with tempfile.TemporaryDirectory() as pasta:
            self.assertEqual(muse.ler_aprendizado(pasta), {"equivalencias": {}, "roteiros": []})
            Path(pasta, "aprendizado.json").write_text(json.dumps(
                {"equivalencias": {"voce possui cnpj ativo": "tem cnpj"},
                 "roteiros": [{"site": "carreiras.empresa-exemplo.com", "campos": []}]}), encoding="utf-8")
            aprendizado = muse.ler_aprendizado(pasta)
            self.assertTrue(muse.roteiro_conhecido(aprendizado, "https://carreiras.empresa-exemplo.com/vaga/2"))
            self.assertFalse(muse.roteiro_conhecido(aprendizado, "https://outra.empresa-exemplo.com/vaga/2"))

    def test_pacote_fica_na_pasta_privada_de_candidaturas(self):
        with tempfile.TemporaryDirectory() as pasta:
            vaga = dict(VAGA, chave="a" * 32)
            arquivo = muse.guardar_pacote(Path(pasta) / "candidaturas", vaga, {"vaga": {"titulo": "QA Pleno"}})
            self.assertEqual(arquivo.name, "aaaaaaaaaaaa-pacote.json")
            self.assertEqual(json.loads(arquivo.read_text(encoding="utf-8"))["vaga"]["titulo"], "QA Pleno")
