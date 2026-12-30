"""O preenchimento híbrido: quem dirige, o pacote do Muse, o que conferir nas respostas dele e o que ele aprende. Sem rede."""
import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

from robo import candidatura as c, fila, muse
from robo.__main__ import candidatar, registrar_muse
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
        self.assertTrue(any("não inventar" in limite for limite in pacote["limites"]))
        self.assertNotIn("pretensao", pacote["dados"])
        com_valores = muse.montar_pacote(VAGA, CURRICULO, {"pretensao_pj": "9000", "pretensao_clt": "7000"}, {}, ["regra"], [{"pergunta": "p", "resposta": "r"}])
        self.assertEqual((com_valores["dados"]["pretensao"], com_valores["orientacoes"], len(com_valores["exemplos"])), ("7000", ["regra"], 1))


    def test_pacote_leva_o_que_o_cadastro_ja_responde(self):
        config = {"contratos": ["PJ", "CLT"], "modelos": ["remoto"], "niveis": ["pleno", "senior"], "cargo": "QA / Testes de software", "bloqueio": [{"nome": "Acme"}]}
        dados = c.dados_da_pessoa(CURRICULO, {}, VAGA, {"Cypress": 3}, config)
        enviado = muse.montar_pacote(VAGA, CURRICULO, dados, {})["dados"]
        self.assertEqual([enviado[x] for x in ("contratos", "modelos", "niveis", "cargo", "anos")],
                         ["PJ, CLT", "Remoto", "Pleno, Sênior", "QA / Testes de software", {"cypress": "3"}])
        self.assertNotIn("Acme", json.dumps(enviado))


class Revisao(unittest.TestCase):
    """O que a pessoa informou é um guia: nada é recusado, só apontado."""
    DADOS = {"telefone": "+55 81 90000-0000", "ingles": "Intermediário", "pretensao_pj": "9000", "pretensao_clt": "7000", "cidade": "Recife, PE", "origem": "Himalayas"}

    def conferir(self, campos, respostas, dados=DADOS, prontas=None, ditas=()):
        return muse.conferir_respostas(campos, respostas, CURRICULO, dados, prontas, ditas)

    def achado(self, campo_, valor, *fontes, **resto):
        """"" quando está tudo certo, "corrigir" ou "revisar"."""
        feitas, corrigir, revisar, _ = self.conferir([campo_], [{"n": 1, "valor": valor, "fontes": list(fontes)}], **resto)
        self.assertLessEqual(len(corrigir) + len(revisar), 1)
        self.assertTrue(feitas or corrigir)
        return "corrigir" if corrigir else "revisar" if revisar else ""

    def test_piloto_de_verdade_nao_trava(self):
        """As três perguntas em que as travas antigas pararam a primeira candidatura."""
        self.assertEqual(self.achado(campo(1, "Pretensão salarial"), "7000", "dados.pretensao_clt"), "")
        self.assertEqual(self.achado(campo(1, "Onde você encontrou essa vaga? (Opcional)", "lista", ["LinkedIn", "Outro"]), "Outro"), "")
        self.assertEqual(self.achado(campo(1, "Você trabalha na empresa Exemplo?", "escolha", ["Sim", "Não"], valor="Não"), "Não"), "revisar")

    def test_contradizer_a_pessoa_e_para_corrigir(self):
        for rotulo, certo, errado in (("Telefone", "(81) 90000-0000", "(81) 91111-1111"), ("Pretensão salarial PJ", "R$ 9.000,00", "R$ 12.000"),
                                      ("Cidade", "Recife", "Olinda, PE")):
            with self.subTest(rotulo):
                self.assertEqual(self.achado(campo(1, rotulo), certo), "")
                self.assertEqual(self.achado(campo(1, rotulo), errado, "titulo"), "corrigir")
        self.assertEqual(self.achado(campo(1, "Telefone"), "(81) 90000-0000", dados={}), "revisar")
        self.assertEqual(self.achado(campo(1, "Telefone"), "(81) 91111-1111", ditas=[{"pergunta": "Telefone", "resposta": "(81) 91111-1111"}]), "", "o que ela disse agora vale mais")
        niveis = campo(1, "English level", "lista", ["Basic", "Intermediate", "Advanced"])
        self.assertEqual((self.achado(niveis, "Intermediate"), self.achado(niveis, "Advanced")), ("", "corrigir"))
        frase = {"por que qa": "Gosto de achar falhas antes do cliente."}
        self.assertEqual(self.achado(campo(1, "Por que QA?", "longo"), "Acho falhas antes do cliente ver.", prontas=frase), "revisar")

    def test_experiencia_inventada_e_para_corrigir(self):
        cypress, java = campo(1, "Você já trabalhou com Cypress?"), campo(1, "Você já trabalhou com Java?", "escolha", ["Sim", "Não"])
        self.assertEqual(self.achado(cypress, "Sim", "experiencias.0.itens.0"), "")
        self.assertEqual((self.achado(java, "Sim", "titulo"), self.achado(java, "Não")), ("corrigir", "revisar"))
        self.assertEqual(self.achado(java, "Sim", dados=dict(self.DADOS, anos={"java": "2"})), "revisar")
        projeto = campo(1, "Conte sobre um projeto", "longo")
        self.assertEqual(self.achado(projeto, "Automatizo testes com Cypress.", "titulo"), "")
        self.assertEqual(self.achado(projeto, "Automatizo testes com Playwright desde 2019.", "titulo"), "corrigir")

    def test_aceitar_pj_ou_clt_vem_do_cadastro(self):
        pj = campo(1, "4. Você está aberta para contratação como PJ? *")
        dos_dois, so_clt = dict(self.DADOS, contratos="PJ, CLT"), dict(self.DADOS, contratos="CLT")
        for valor in ("Sim", "Sim, aceito PJ"):
            self.assertEqual((self.achado(pj, valor, dados=dos_dois), self.achado(pj, valor, dados=so_clt)), ("", "corrigir"))
        self.assertEqual((self.achado(pj, "Não", dados=dos_dois), self.achado(pj, "Não", dados=so_clt)), ("corrigir", ""))
        self.assertEqual(self.achado(campo(1, "Aceita CLT?", "escolha", ["Sim", "Não"]), "Sim", dados=dos_dois), "")
        for outra in ("Já trabalhou como PJ?", "Tem disponibilidade para emitir nota com CNPJ PJ?", "Aceita migrar de PJ para CLT?"):
            self.assertEqual(self.achado(campo(1, outra, "escolha", ["Sim", "Não"]), "Sim", dados=dos_dois), "revisar", outra)

    def test_caminho_ate_a_vaga_nao_e_dado_sensivel(self):
        rotulo = "2. Você chegou até esta oportunidade por meio de alguma instituição, parceiro ou comunidade de inclusão e empregabilidade (PcD ou não PcD)? *"
        opcoes = ["Instituto Exemplo", "Não estou vinculado a nenhuma instituição"]
        self.assertEqual(self.achado(campo(1, rotulo, "lista", opcoes), opcoes[1]), "revisar")
        self.assertEqual(self.achado(campo(1, rotulo, "lista", opcoes), opcoes[0]), "corrigir", "o sim pode revelar algo sensível")
        self.assertEqual(self.achado(campo(1, "Você é uma pessoa com deficiência (PcD)?", "escolha", ["Sim", "Não"]), "Não"), "corrigir")

    def test_a_palavra_da_pessoa_nao_volta_como_erro(self):
        java, pcd = campo(1, "Você já trabalhou com Java?"), campo(2, "Você é uma pessoa com deficiência (PcD)?")
        for valor in ("Não", ""):  # sensível: conta como respondido, mesmo sem o valor, e não fica guardado
            feitas, *resto = self.conferir([java, pcd], [{"n": 1, "valor": "Sim", "da_pessoa": True}, {"n": 2, "valor": valor, "da_pessoa": True}])
            self.assertEqual(([f["n"] for f in feitas], resto), ([1], [[], [], []]))
        dita = [{"pergunta": pcd["rotulo"], "resposta": "Não"}]
        self.assertEqual(self.conferir([pcd], [{"n": 2, "valor": "Não"}], ditas=dita), ([], [], [], []))
        self.assertEqual(self.achado(java, "Sim", ditas=[{"pergunta": "Aceita viajar?", "resposta": "Sim"}]), "corrigir", "um sim não serve para outra pergunta")
        self.assertEqual(self.achado(java, "Sim", ditas=[{"pergunta": java["rotulo"], "resposta": "Sim"}]), "")

    def test_sensivel_que_ela_ja_respondeu_no_app_e_reaproveitado(self):
        prontas = {"voce e uma pessoa com deficiencia pcd": "Não", "aceita viajar a trabalho": "Não"}
        opcoes = ["Sim", "Não"]
        igual, parecida = campo(1, "3. Você é uma pessoa com deficiência (PcD)? *", "escolha", opcoes), campo(1, "Possui alguma deficiência?", "escolha", opcoes)
        self.assertEqual(self.conferir([igual], [{"n": 1, "valor": "Não"}], prontas=prontas), ([], [], [], []))
        self.assertEqual(self.achado(igual, "Sim", prontas=prontas), "corrigir")
        fonte = lambda chave: [{"n": 1, "valor": "Não", "fontes": [f"respostas_prontas.{chave}"]}]
        feitas, corrigir, revisar, faltam = self.conferir([parecida], fonte("voce e uma pessoa com deficiencia pcd"), prontas=prontas)
        self.assertEqual((feitas, corrigir, len(revisar), faltam), ([], [], 1, []))
        self.assertEqual(len(self.conferir([parecida], fonte("aceita viajar a trabalho"), prontas=prontas)[1]), 1, "um não de outro assunto não serve")
        self.assertEqual(len(self.conferir([parecida], [{"n": 1, "valor": "Não"}], prontas=prontas)[1]), 1, "sem dizer de onde veio, é dedução")

    def test_o_que_e_da_pessoa_nem_fica_guardado(self):
        campos = [campo(1, "CPF"), campo(2, "Li e concordo", "aceite", ["Li e concordo"])]
        feitas, corrigir, _, faltam = self.conferir(campos, [{"n": n, "valor": "qualquer"} for n in (1, 2)])
        self.assertEqual((feitas, len(corrigir), len(faltam)), ([], 2, 2))

    def test_curriculo_anexado_e_campo_inexistente(self):
        self.assertEqual(self.achado(campo(1, "Currículo", "arquivo"), "curriculo.pdf"), "")
        self.assertEqual(self.conferir([], [{"n": 9, "valor": "x"}]), ([], [], [], []))


class ComRegistro(unittest.TestCase):
    """O caminho por arquivos: o Muse conta o que fez, o robô guarda, aprende e avisa o app."""
    CHAVE = "a" * 32

    class BancoFalso:
        def __init__(self, vaga): self.vaga, self.ditas, self.leituras, self.perguntas, self.aprendidas = vaga, [], 0, [], {}
        def cadastro(self):
            self.leituras += 1
            return {"curriculo": dict(CURRICULO, ferramentas=[]), "habilidades": [], "bloqueio": [{"nome": "Acme", "contem": ["acme"]}]}, []
        def vagas(self): return [self.vaga]
        def respostas(self): return {}
        def respostas_prontas(self): return {"dado:telefone": "+55 81 90000-0000"}
        def situar_candidatura(self, id_, **campos): self.ditas.append((campos["situacao"], campos["faltam"], campos["recado"]))
        def candidaturas_do_muse(self): return ["v1"]
        def duvidas(self): return []
        def guardar_resumo(self, id_, resumo): self.resumo = resumo
        def marcar_enviada(self, id_, quando): self.vaga["status"] = "enviada"
        def perguntar_no_app(self, linhas): self.perguntas += [l["chave"] for l in linhas]
        def guardar_aprendidas(self, respostas): self.aprendidas.update(respostas)

    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.privado = Path(pasta.name)
        (self.privado / "muse.json").write_text('{"ativo": true}', encoding="utf-8")
        self.banco = self.BancoFalso(dict(VAGA, id="v1", chave=self.CHAVE, status="aprovada", descricao="Testes"))
        self.trocas = muse.como_registrar(self.privado / "candidaturas", self.banco.vaga)
        self.pedido = Path(self.trocas["grave_em"])
        self.pedido.parent.mkdir(parents=True)

    def pedir(self, texto=None, **mudar):
        corpo = {"endereco": "https://carreiras.example.com/vaga/1",
                 "campos": [campo(1, "Telefone"), campo(2, "Conte sobre um projeto", "longo"), campo(3, "Li e concordo", "aceite", ["Li e concordo"]), campo(4, "Você possui CNPJ ativo?")],
                 "respostas": [{"n": 1, "valor": "+55 81 90000-0000"}, {"n": 2, "valor": "Lidero testes com Playwright desde 2015.", "fontes": ["titulo"]}], **mudar}
        self.pedido.write_text(texto if texto is not None else json.dumps(corpo), encoding="utf-8")
        self.conferir()
        resultado = Path(self.trocas["leia_em"])
        return json.loads(resultado.read_text(encoding="utf-8")) if resultado.exists() else None

    def conferir(self):
        registrar_muse(self.banco, {}, {}, None, self.privado, lambda *_: None)


class Registro(ComRegistro):
    def test_guarda_tudo_e_aponta_o_que_olhar(self):
        r = self.pedir()
        self.assertEqual(([x["n"] for x in r["corrigir"]], r["revisar"], [f["n"] for f in r["faltam"]]), ([2], [], [3, 4]))
        self.assertFalse(self.pedido.exists())
        situacao, faltam, recado = self.banco.ditas[0]
        self.assertEqual((situacao, faltam), ("muse", 1))  # o aceite não conta: é sempre da pessoa
        self.assertIn("Conte sobre um projeto", recado)
        registro = c.registros(self.privado / "candidaturas")[0]
        self.assertEqual(registro["respostas"][0], {"pergunta": "Telefone", "resposta": "+55 81 90000-0000", "origem": "muse", "fonte": "perfil"})
        self.assertIn("revisar", registro["respostas"][1])
        self.assertIsNone(registro["enviada_em"])
        self.assertEqual(self.banco.perguntas, ["voce possui cnpj ativo"])  # fica no app para ela responder uma vez

    def test_corrigir_troca_a_resposta_e_outra_pagina_soma(self):
        self.pedir()
        self.assertEqual(self.pedir(respostas=[{"n": 1, "valor": "+55 81 90000-0000"}, {"n": 2, "valor": "Automatizo testes com Cypress.", "fontes": ["titulo"]}])["corrigir"], [])
        self.pedir(campos=[campo(1, "Cargo atual")], respostas=[{"n": 1, "valor": "Analista de QA", "fontes": ["titulo"]}])
        respostas = c.registros(self.privado / "candidaturas")[0]["respostas"]
        self.assertEqual([r["pergunta"] for r in respostas], ["Telefone", "Conte sobre um projeto", "Cargo atual"])
        self.assertFalse(any("revisar" in r for r in respostas))

    def test_aprende_o_que_a_pessoa_disse(self):
        ditas = [{"pergunta": "Você possui CNPJ ativo?", "resposta": "Sim"}, {"pergunta": "Qual seu CPF?", "resposta": "000"},
                 {"pergunta": "Por que quer trabalhar aqui?", "resposta": "Gosto do produto"}]
        for _ in range(2):
            r = self.pedir(respostas=[{"n": 4, "valor": "Sim"}], aprendidas=ditas, orientacoes=["Sem contrato, use a menor pretensão", "Meu CPF é 000", 5])
        self.assertEqual((r["corrigir"], r["revisar"]), ([], []))
        self.assertEqual(self.banco.aprendidas, {"voce possui cnpj ativo": "Sim"})
        self.assertEqual(muse.ler_aprendizado(self.privado)["orientacoes"], ["Sem contrato, use a menor pretensão"])

    def test_aprende_a_resposta_marcada_como_dela_menos_a_sensivel(self):
        r = self.pedir(campos=[campo(1, "Você possui CNPJ ativo?"), campo(2, "Você é uma pessoa com deficiência (PcD)?")],
                       respostas=[{"n": 1, "valor": "Sim", "da_pessoa": True}, {"n": 2, "valor": "SEGREDO", "da_pessoa": True}])
        self.assertEqual((r["corrigir"], r["revisar"], r["faltam"]), ([], [], []))
        self.assertEqual(self.banco.aprendidas, {"voce possui cnpj ativo": "Sim"})
        self.assertEqual(self.banco.perguntas, ["voce possui cnpj ativo"])
        self.assertFalse([a for a in self.privado.rglob("*.json") if "SEGREDO" in a.read_text(encoding="utf-8")])

    def test_exemplos_so_de_candidatura_enviada(self):
        self.pedir(campos=[campo(1, "Qual sua vivência com automação?"), campo(2, "Por que nossa empresa?"), campo(3, "Prefere manhã ou tarde?")],
                   respostas=[{"n": 1, "valor": "Uso Cypress.", "fontes": ["titulo"]}, {"n": 2, "valor": "Gosto.", "fontes": ["titulo"]}, {"n": 3, "valor": "Tarde"}])
        feitas = c.registros(self.privado / "candidaturas")
        self.assertEqual(muse.exemplos_de_enviadas(feitas, [self.banco.vaga]), [])
        self.assertEqual(muse.exemplos_de_enviadas(feitas + [{"vaga": {}}], [dict(self.banco.vaga, status="enviada")]),
                         [{"pergunta": "Qual sua vivência com automação?", "resposta": "Uso Cypress."}])

    def test_empresa_bloqueada_e_vaga_que_saiu_param_tudo(self):
        r = self.pedir(endereco="https://carreiras.acme.com/vaga/1")
        self.assertIn("bloqueada", r["pare"])
        self.assertEqual((self.banco.ditas[0][0], c.registros(self.privado / "candidaturas")), ("parou", []))
        self.banco.vaga["status"] = "pulada"
        self.assertIn("Para enviar", self.pedir()["pare"])

    def test_arquivo_ruim_vira_erro_e_nao_trava(self):
        for mudar in ({"campos": []}, {"campos": [{"n": 1}]}, {"campos": [campo(1, "A b"), campo(1, "C d")]}, {"respostas": "x"}, {"respostas": [{"n": [1]}]},
                      {"respostas": [{"n": 1, "valor": "x", "fontes": 5}]}, {"endereco": "http://x.com"}, {"campos": [campo(1, "Nome", "senha")]}, {"aprendidas": 5}):
            with self.subTest(mudar):
                self.assertTrue(self.pedir(**mudar)["erro"])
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

    def test_o_pacote_ensina_a_registrar_e_limpa_o_antigo(self):
        self.pedir()
        original, perfil, ditas = dict(CURRICULO, ferramentas=[]), {"habilidades": []}, []
        from robo import curriculo
        pdf = curriculo.caminho_do_pdf(self.privado / "curriculos", original, self.banco.vaga)
        pdf.parent.mkdir(parents=True)
        pdf.write_bytes(b"x")
        with contextlib.redirect_stdout(io.StringIO()):
            candidatar(self.banco, original, perfil, {"bloqueio": []}, self.banco.vaga, self.privado, lambda s, *a, **k: ditas.append(s))
        pacote = json.loads(next((self.privado / "candidaturas").glob("*-pacote.json")).read_text(encoding="utf-8"))
        self.assertEqual((ditas, pacote["registro"]["grave_em"]), (["muse"], str(self.pedido)))
        self.assertFalse(Path(self.trocas["leia_em"]).exists())

    def test_reiniciar_a_busca_mantem_o_pedido_do_muse(self):
        banco, pedidos = object.__new__(Banco), []
        banco._pedir = lambda metodo, caminho, *_: pedidos.append(caminho)
        banco.soltar_candidaturas()
        self.assertIn("in.(preenchendo,abrir,conferir)", pedidos[0])
        # como ele não some sozinho, a pessoa precisa poder cancelar
        app = (Path(__file__).parents[1] / "docs" / "dados.js").read_text(encoding="utf-8")
        self.assertRegex(app, r"cancelarCandidatura\(id\).*in\.\(pedida,muse\)")


class Envio(ComRegistro):
    """Com "enviar" ligado, o toque em Candidatar autoriza o Muse a enviar, mas só o que está inteiro e sem nada a conferir."""
    CNPJ, PCD = "Você possui CNPJ ativo?", "Você é uma pessoa com deficiência (PcD)?"

    def setUp(self):
        super().setUp()
        (self.privado / "muse.json").write_text('{"ativo": true, "enviar": true}', encoding="utf-8")
        self.duvidas, self.pedidos = [], ["v1"]
        self.banco.duvidas = lambda: self.duvidas
        self.banco.candidaturas_do_muse = lambda: self.pedidos
        self.banco.perguntar_no_app = lambda linhas: self.duvidas.extend(dict(l, resposta=None, dispensada=False) for l in linhas if l["chave"].startswith("vaga:"))
        self.inteira = dict(campos=[campo(1, "Telefone"), campo(2, "Li e aceito a política de privacidade", "aceite", ["Sim"])],
                            respostas=[{"n": 1, "valor": "+55 81 90000-0000"}, {"n": 2, "valor": "Sim"}])

    def avisar(self, situacao, **mais):
        return self.pedir(json.dumps({"situacao": situacao, **mais}))

    def ponto(self):
        return fila.guardado(self.privado / "candidaturas", self.CHAVE[:12])

    def registro(self):
        return c.registros(self.privado / "candidaturas")[0]

    def test_inteira_e_liberada_uma_vez_e_marcada_quando_o_site_confirma(self):
        self.pedir(**self.inteira)
        self.assertEqual((self.avisar("revisao")["liberada"], self.ponto()), (True, "enviando"))
        self.assertIn("enviando", self.banco.ditas[-1][2])
        de_novo = self.avisar("revisao")
        self.assertFalse(de_novo["liberada"], "enviar duas vezes duplicaria a candidatura")
        self.assertEqual(self.banco.vaga["status"], "aprovada")
        self.avisar("enviada")
        self.assertEqual((self.banco.vaga["status"], self.banco.ditas[-1][0]), ("enviada", "enviada"))
        self.assertTrue(self.registro()["enviada_em"])
        self.assertEqual([(r["pergunta"], r["resposta"], r["de"]) for r in self.banco.resumo["respostas"]],
                         [("Telefone", "+55 81 90000-0000", "perfil"), ("Li e aceito a política de privacidade", "Aceito", "muse")])

    def test_nao_libera_com_algo_faltando_ou_errado(self):
        casos = (dict(self.inteira, respostas=self.inteira["respostas"][:1]),
                 dict(self.inteira, respostas=[{"n": 1, "valor": "11 11111-1111"}, {"n": 2, "valor": "Sim"}]),
                 dict(campos=[campo(1, "Aceito receber novidades e os termos", "aceite", ["Sim"])], respostas=[{"n": 1, "valor": "Sim"}]),
                 dict(campos=[campo(1, self.PCD)], respostas=[{"n": 1, "valor": "Não"}]),
                 dict(campos=[campo(1, "Currículo", "arquivo")], respostas=[]))
        for caso in casos:
            with self.subTest(caso):
                muse.limpar_conferencia(self.privado / "candidaturas", self.banco.vaga)
                self.pedir(**caso)
                r = self.avisar("revisao")
                self.assertEqual((r["liberada"], len(r["falta_para_enviar"]), self.ponto()), (False, 1, "em_revisao"))
                self.assertIn("Confira e envie", self.banco.ditas[-1][2])

    def test_o_que_falta_em_uma_pagina_vale_na_revisao_da_ultima(self):
        self.pedir(campos=[campo(1, self.CNPJ)], respostas=[])
        self.pedir(**self.inteira)
        self.assertEqual(self.avisar("revisao")["falta_para_enviar"], [f"{self.CNPJ}: falta responder"])
        self.pedir(campos=[campo(1, self.CNPJ)], respostas=[{"n": 1, "valor": "Sim", "da_pessoa": True}])
        self.assertTrue(self.avisar("revisao")["liberada"])

    def test_sem_pagina_contada_pedido_cancelado_ou_desligado_nao_libera(self):
        self.assertFalse(self.avisar("revisao")["liberada"])
        self.pedir(**self.inteira)
        self.pedidos.clear()
        self.assertNotIn("liberada", self.avisar("revisao"))
        self.pedidos.append("v1")
        (self.privado / "muse.json").write_text('{"ativo": true}', encoding="utf-8")
        self.assertNotIn("liberada", self.avisar("revisao"))

    def test_deducao_vira_pergunta_para_confirmar(self):
        turno = campo(1, "Prefere manhã ou tarde?")
        for resposta, liberada in (("Tarde", True), (None, True), ("Manhã", False)):
            with self.subTest(resposta):
                self.duvidas.clear()
                muse.limpar_conferencia(self.privado / "candidaturas", self.banco.vaga)
                self.pedir(campos=[turno], respostas=[{"n": 1, "valor": "Tarde"}])
                self.assertEqual((self.avisar("revisao")["confirmar"], self.ponto()), ([turno["rotulo"]], "esperando_a_pessoa"))
                self.assertEqual([d["opcoes"] for d in self.duvidas], [["Tarde"]], "o app mostra a resposta dele já escrita")
                self.duvidas[0].update(resposta=resposta, dispensada=not resposta)
                r = self.avisar("revisao")
                self.assertEqual(r["liberada"], liberada)
        self.pedir(campos=[turno], respostas=[{"n": 1, "valor": "Manhã"}])
        self.assertTrue(self.avisar("revisao")["liberada"], "trocou pela resposta dela")

    def test_falha_ao_enviar_pede_para_conferir_no_site(self):
        self.pedir(**self.inteira)
        self.avisar("revisao")
        self.avisar("travou", erros=["Apareceu um CAPTCHA"])
        self.assertEqual(self.banco.ditas[-1][0], "parou")
        self.assertIn("Confira no site se foi enviada", self.banco.ditas[-1][2])

    def test_o_pacote_so_fala_em_enviar_se_estiver_ligado(self):
        ligado, desligado = (json.dumps([muse.montar_pacote(VAGA, CURRICULO, {}, {}, enviar=e)["limites"], muse.como_registrar("x", self.banco.vaga, e)["passos"]], ensure_ascii=False) for e in (True, False))
        self.assertIn("liberada", ligado)
        self.assertNotIn("liberada", desligado)
        self.assertIn("não enviar: parar", desligado)


class PaginaRecontada(ComRegistro):
    def test_resposta_que_nao_veio_de_novo_continua_no_registro(self):
        """O caso real: o Muse voltou depois da dúvida e contou a mesma página só com o que mudou."""
        pcd = "1. Você é uma pessoa com deficiência (PcD)? *"
        campos = [campo(1, pcd, "escolha", ["Sim", "Não"]), campo(2, "Aceita viajar a trabalho?"), campo(3, "Alguma observação?", obrigatorio=False)]
        self.pedir(campos=campos, respostas=[{"n": 2, "valor": "Sim"}])
        self.banco.duvidas = lambda: [{"chave": "vaga:v1:x", "pergunta": pcd, "resposta": "Não", "dispensada": False}]
        self.pedir(campos=campos, respostas=[{"n": 3, "valor": "Nenhuma"}])
        registro = c.registros(self.privado / "candidaturas")[0]
        self.assertEqual({r["pergunta"]: (r["resposta"], r["origem"]) for r in registro["respostas"]},
                         {"Aceita viajar a trabalho?": ("Sim", "muse"), "Alguma observação?": ("Nenhuma", "muse"), pcd: ("Não", "pessoa")})
        self.assertEqual(registro["faltam"], [])
        self.pedir(json.dumps({"situacao": "revisao"}))
        self.assertEqual({r["pergunta"]: r["de"] for r in self.banco.resumo["respostas"]}[pcd], "voce")

    def test_pedido_novo_nao_mistura_com_o_registro_antigo(self):
        self.pedir()
        muse.limpar_conferencia(self.privado / "candidaturas", self.banco.vaga)
        self.assertEqual(c.registros(self.privado / "candidaturas"), [])
        self.assertEqual(len(list((self.privado / "candidaturas" / "antigas").iterdir())), 1, "o antigo fica guardado")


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
            self.assertEqual(muse.ler_aprendizado(pasta), {"equivalencias": {}, "roteiros": [], "orientacoes": []})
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
