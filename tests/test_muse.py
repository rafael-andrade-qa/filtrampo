"""O preenchimento híbrido: quem dirige, o pacote do Muse e as travas das respostas dele. Sem rede."""
import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

from robo import candidatura as c, muse
from robo.__main__ import candidatar, conferir_muse
from robo.banco import Banco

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
    DADOS = {"telefone": "+55 81 90000-0000", "ingles": "Intermediário", "pretensao_pj": "9000", "contrato": "pj", "cidade": "Recife, PE"}

    def conferir(self, campos, respostas, dados=DADOS, prontas=None):
        return muse.conferir_respostas(campos, respostas, CURRICULO, dados, prontas)

    def aceita(self, campo_, valor, *fontes, prontas=None, dados=DADOS):
        return bool(self.conferir([campo_], [{"n": campo_["n"], "valor": valor, "fontes": list(fontes)}], dados, prontas)[0])

    def test_o_que_a_pessoa_informou_manda(self):
        for rotulo, certo, errado in (("Telefone", "(81) 90000-0000", "(81) 91111-1111"), ("Pretensão salarial", "R$ 9.000,00", "R$ 12.000"),
                                      ("Cidade", "Recife, PE", "Olinda, PE")):
            with self.subTest(rotulo):
                self.assertTrue(self.aceita(campo(1, rotulo), certo))
                self.assertFalse(self.aceita(campo(1, rotulo), errado, "titulo"))
        self.assertFalse(self.aceita(campo(1, "Telefone"), "(81) 90000-0000", "titulo", dados={}))
        niveis = campo(1, "English level", "lista", ["Basic", "Intermediate", "Advanced"])
        self.assertTrue(self.aceita(niveis, "Intermediate"))
        self.assertFalse(self.aceita(niveis, "Advanced", "competencias.1"))
        self.assertFalse(self.aceita(niveis, "Intermediate", "competencias.1", dados={}))

    def test_sim_so_com_prova_e_nao_e_da_pessoa(self):
        cypress, java = campo(1, "Você já trabalhou com Cypress?"), campo(1, "Você já trabalhou com Java?", "escolha", ["Sim", "Não"])
        self.assertTrue(self.aceita(cypress, "Sim", "experiencias.0.itens.0"))
        self.assertFalse(self.aceita(cypress, "Sim", "titulo"))
        self.assertFalse(self.aceita(java, "Sim", "experiencias.0.itens.0"))
        self.assertFalse(self.aceita(java, "Não", "experiencias.0.itens.0"))
        self.assertFalse(self.aceita(campo(1, "Tem disponibilidade para viajar?"), "Sim", "titulo"))
        self.assertTrue(self.aceita(campo(1, "Está com o CNPJ aberto?"), "Sim", "respostas_prontas.tem cnpj", prontas={"tem cnpj": "Sim"}))
        self.assertFalse(self.aceita(campo(1, "Está com o CNPJ aberto?"), "Sim", "respostas_prontas.tem cnpj", prontas={"tem cnpj": "Não"}))

    def test_anos_e_salario_nao_sao_deduzidos(self):
        self.assertFalse(self.aceita(campo(1, "Quantos anos de experiência com testes?", "numero"), "4", "experiencias.0.itens.0"))
        self.assertFalse(self.aceita(campo(1, "Nível de senioridade", "lista", ["De 5 a 8 anos"]), "De 5 a 8 anos", "titulo"))
        self.assertFalse(self.aceita(campo(1, "Último salário recebido"), "9000", "dados.pretensao_pj"))

    def test_resposta_com_fonte_e_opcao_exata_passa(self):
        campos = [campo(1, "Qual sua vivência com automação?", "longo"),
                  campo(2, "English level", "lista", ["Basic", "Intermediate", "Advanced"])]
        aceitas, recusadas, faltam = self.conferir(campos, [
            {"n": 1, "valor": "Automatizo testes com Cypress.", "fontes": ["experiencias.0.itens.0"]},
            {"n": 2, "valor": "Intermediate", "fontes": ["dados.ingles"]}])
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


class Conferencia(unittest.TestCase):
    """O caminho por arquivos: o Muse pede, o robô confere e o app fica sabendo."""
    CHAVE = "a" * 32

    class BancoFalso:
        def __init__(self, vaga): self.vaga, self.ditas, self.leituras = vaga, [], 0
        def cadastro(self):
            self.leituras += 1
            return {"curriculo": dict(CURRICULO, ferramentas=[]), "habilidades": [], "bloqueio": [{"nome": "Acme", "contem": ["acme"]}]}, []
        def vagas(self): return [self.vaga]
        def respostas(self): return {}
        def respostas_prontas(self): return {"dado:telefone": "+55 81 90000-0000"}
        def situar_candidatura(self, id_, **campos): self.ditas.append((campos["situacao"], campos["faltam"], campos["recado"]))

    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.privado = Path(pasta.name)
        (self.privado / "muse.json").write_text('{"ativo": true}', encoding="utf-8")
        self.banco = self.BancoFalso(dict(VAGA, id="v1", chave=self.CHAVE, status="aprovada", descricao="Testes"))
        self.trocas = muse.como_conferir(self.privado / "candidaturas", self.banco.vaga)
        self.pedido = Path(self.trocas["grave_em"])
        self.pedido.parent.mkdir(parents=True)

    def pedir(self, texto=None, **mudar):
        corpo = {"endereco": "https://carreiras.example.com/vaga/1",
                 "campos": [campo(1, "Telefone"), campo(2, "Conte sobre um projeto", "longo"), campo(3, "Li e concordo", "aceite", ["Li e concordo"])],
                 "respostas": [{"n": 1, "valor": "+55 81 90000-0000", "fontes": ["dados.telefone"]},
                               {"n": 2, "valor": "Lidero testes com Playwright desde 2015.", "fontes": ["titulo"]}], **mudar}
        self.pedido.write_text(texto if texto is not None else json.dumps(corpo), encoding="utf-8")
        self.conferir()
        resultado = Path(self.trocas["leia_em"])
        return json.loads(resultado.read_text(encoding="utf-8")) if resultado.exists() else None

    def conferir(self):
        conferir_muse(self.banco, {}, {}, None, self.privado, lambda *_: None)

    def test_so_volta_como_aceito_o_que_passa(self):
        r = self.pedir()
        self.assertEqual(([a["n"] for a in r["aceitas"]], [x["n"] for x in r["recusadas"]], [f["n"] for f in r["faltam"]]), ([1], [2], [2, 3]))
        self.assertFalse(self.pedido.exists())
        self.assertEqual(self.banco.ditas[0][:2], ("muse", 1))  # o aceite não conta: é sempre da pessoa
        registro = c.registros(self.privado / "candidaturas")[0]
        self.assertEqual(registro["respostas"], [{"pergunta": "Telefone", "resposta": "+55 81 90000-0000", "origem": "muse"}])
        self.assertIsNone(registro["enviada_em"])

    def test_segunda_pagina_soma_no_registro(self):
        self.pedir()
        self.pedir(campos=[campo(1, "Cargo atual")], respostas=[{"n": 1, "valor": "Analista de QA", "fontes": ["titulo"]}])
        self.assertEqual([r["pergunta"] for r in c.registros(self.privado / "candidaturas")[0]["respostas"]], ["Telefone", "Cargo atual"])

    def test_empresa_bloqueada_e_vaga_que_saiu_param_tudo(self):
        r = self.pedir(endereco="https://carreiras.acme.com/vaga/1")
        self.assertIn("bloqueada", r["erro"])
        self.assertEqual((r["aceitas"], self.banco.ditas[0][0]), ([], "parou"))
        self.banco.vaga["status"] = "pulada"
        self.assertIn("não preencha", self.pedir()["erro"])

    def test_arquivo_ruim_vira_erro_e_nao_trava(self):
        for mudar in ({"campos": []}, {"campos": [{"n": 1}]}, {"campos": [campo(1, "A b"), campo(1, "C d")]}, {"respostas": "x"}, {"respostas": [{"n": [1]}]},
                      {"respostas": [{"n": 1, "valor": "x", "fontes": 5}]}, {"endereco": "http://x.com"}, {"campos": [campo(1, "Nome", "senha")]}):
            with self.subTest(mudar):
                r = self.pedir(**mudar)
                self.assertTrue(r["erro"])
                self.assertEqual(r["aceitas"], [])
                self.assertFalse(self.pedido.exists())

    def test_espera_o_arquivo_terminar_de_ser_gravado(self):
        self.assertIsNone(self.pedir('{"campos": ['))
        self.assertTrue(self.pedido.exists())
        os.utime(self.pedido, (1, 1))
        self.conferir()
        self.assertIn("JSON", json.loads(Path(self.trocas["leia_em"]).read_text(encoding="utf-8"))["erro"])

    def test_sem_pedido_ou_desligado_nem_consulta_o_banco(self):
        self.conferir()
        (self.privado / "muse.json").write_text('{"ativo": false}', encoding="utf-8")
        self.assertIsNone(self.pedir())
        self.assertEqual(self.banco.leituras, 0)

    def test_o_pacote_ensina_a_pedir_a_conferencia_e_limpa_a_antiga(self):
        self.pedir()
        original, perfil, ditas = dict(CURRICULO, ferramentas=[]), {"habilidades": []}, []
        from robo import curriculo
        pdf = curriculo.caminho_do_pdf(self.privado / "curriculos", original, self.banco.vaga)
        pdf.parent.mkdir(parents=True)
        pdf.write_bytes(b"x")
        with contextlib.redirect_stdout(io.StringIO()):
            candidatar(self.banco, original, perfil, {"bloqueio": []}, self.banco.vaga, self.privado, lambda s, *a, **k: ditas.append(s))
        pacote = json.loads(next((self.privado / "candidaturas").glob("*-pacote.json")).read_text(encoding="utf-8"))
        self.assertEqual((ditas, pacote["conferencia"]["grave_em"]), (["muse"], str(self.pedido)))
        self.assertFalse(Path(self.trocas["leia_em"]).exists())

    def test_reiniciar_a_busca_mantem_o_pedido_do_muse(self):
        banco, pedidos = object.__new__(Banco), []
        banco._pedir = lambda metodo, caminho, *_: pedidos.append(caminho)
        banco.soltar_candidaturas()
        self.assertIn("in.(preenchendo,abrir,conferir)", pedidos[0])
        # como ele não some sozinho, a pessoa precisa poder cancelar
        app = (Path(__file__).parents[1] / "docs" / "dados.js").read_text(encoding="utf-8")
        self.assertRegex(app, r"cancelarCandidatura\(id\).*in\.\(pedida,muse\)")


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
