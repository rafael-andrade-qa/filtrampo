import imaplib
import io
import json
import tempfile
import unittest
from collections import Counter
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path
from urllib.error import HTTPError

from robo import cadastro, ciclo, configurar, curriculo, empresas, fontes, regras
from robo.__main__ import rodar_no_servidor
from robo.banco import ErroBanco, Servidor
from robo.texto import esta_em_ingles, idioma, limpar_html, maior_salario, normalizar

AGORA = datetime(2026, 12, 28, 12, tzinfo=timezone.utc)
CONFIG = {
    "nota_minima": 3.0,
    "pisos": {"pleno": {"PJ": 6000, "CLT": 4000}, "senior": {"PJ": 9000, "CLT": 7000}},
    "bloqueio": [
        {"nome": "Acme", "contem": ["acme"]},
        {"nome": "Norte", "contem": ["norte seguro"], "nome_exato": ["norte", "norte bank"]},
        {"nome": "eExemplo", "contem": ["eexemplo"]},
        {"nome": "XYZ", "contem": ["xyz"]},
    ],
    "portais": [],
}
PERFIL = {"habilidades": [
    {"nome": "Testes de API", "sinonimos": ["testes de api"], "situacao": "atende", "prova": "Cargo X"},
    {"nome": "Testes E2E", "sinonimos": ["e2e"], "situacao": "atende", "prova": "Cargo X"},
    {"nome": "Cypress", "sinonimos": ["cypress"], "situacao": "parcial", "prova": "Lista"},
    {"nome": "Java", "sinonimos": ["java"], "situacao": "parcial", "prova": "Lista"},
    {"nome": "C#", "sinonimos": ["c#"], "situacao": "parcial", "prova": "Lista"},
    {"nome": "AWS", "sinonimos": ["aws"], "situacao": "falta", "prova": "Não consta"},
]}


def vaga(**campos):
    base = {"titulo": "Analista de QA Sênior", "empresa": "Empresa Boa", "link": "https://ex.com/1",
            "canal": "Gupy", "local": "Remoto", "publicada_em": "2026-12-28T06:00:00+00:00",
            "descricao": "Contratação PJ.\nExperiência com testes de API.\nVivência em testes E2E."}
    return {**base, **campos}


def avaliar(respostas=None, conhecidas=(), **campos):
    return regras.avaliar(vaga(**campos), CONFIG, PERFIL, respostas, conhecidas, AGORA)


class Filtros(unittest.TestCase):
    def descartada(self, trecho, **campos):
        r = avaliar(**campos)
        self.assertEqual(r["status"], "descartada", r)
        self.assertIn(trecho, r["motivo"])

    def test_vaga_boa_passa_com_nota_maxima(self):
        r = avaliar()
        self.assertEqual((r["status"], r["nota"], r["contrato"]), ("nova", 5, "PJ"))

    def test_titulos_que_nao_sao_qa(self):
        for t in ("Desenvolvedor Backend", "Analista de Qualidade de Alimentos", "Product Manager"):
            with self.subTest(t):
                self.descartada("Não é vaga de QA", titulo=t, descricao="Atuar na fábrica.")

    def test_titulos_de_qa(self):
        for t in ("QA Engineer Pleno", "Analista de Testes Sr.", "SDET", "Engenheira de Qualidade de Software"):
            with self.subTest(t):
                self.assertEqual(avaliar(titulo=t)["status"], "nova")

    def test_nivel(self):
        for t in ("QA Júnior", "Estágio em QA", "Analista de Testes Jr", "Gerente de QA"):
            with self.subTest(t):
                self.descartada("Nível", titulo=t)
        for t in ("QA Junior/Pleno/Senior", "QA Jr/Pl"):
            with self.subTest(t):
                self.assertEqual(avaliar(titulo=t)["nivel"], "pleno")

    def test_sem_grupo_marcado_nenhuma_afirmativa_aparece(self):
        for t in ("QA Pleno - Exclusiva PCD", "QA Pleno - Vaga exclusiva p/ pessoas com deficiên", "QA Pleno (vaga afirmativa)"):
            with self.subTest(t):
                self.descartada("Vaga ", titulo=t)
        self.assertEqual(avaliar(titulo="QA Pleno (também para PCD)")["status"], "nova")

    def test_afirmativa_dita_so_no_anuncio(self):
        base = vaga()["descricao"]
        for frase in ("Vaga afirmativa para mulheres.", "Esta é uma vaga exclusiva para pessoas negras.", "Esta vaga é exclusiva para PCD."):
            with self.subTest(frase):
                self.descartada("exclusiva", descricao=f"{base}\n{frase}")
        for frase in ("Temos vagas afirmativas para mulheres em outras áreas.", "Esta vaga não é exclusiva para PCD.", "Todas as vagas são abertas a PCD."):
            with self.subTest(frase):
                self.assertEqual(avaliar(descricao=f"{base}\n{frase}")["status"], "nova")

    def test_bloqueio_pega_variacoes_do_nome(self):
        for e in ("ACME Ltda.", "Norte", "Norte Seguro S.A.", "e-Exemplo", "eExemplo Tecnologia", "XYZ Digital"):
            with self.subTest(e):
                self.descartada("bloqueada", empresa=e)

    def test_bloqueio_nao_pega_nomes_parecidos(self):
        for e in ("Norte Digital", "Norte Azul Tech", "Microxyza"):
            with self.subTest(e):
                self.assertEqual(avaliar(empresa=e)["status"], "nova")

    def test_consultoria_que_cita_empresa_bloqueada_gera_alerta_grave(self):
        r = avaliar(descricao=vaga()["descricao"] + "\nCliente: Norte Seguro.")
        self.assertEqual(r["status"], "nova")
        self.assertTrue(any(a["grave"] and "Norte" in a["texto"] for a in r["avisos"]))

    def test_modalidade(self):
        self.descartada("remota", local="São Paulo (Híbrido)")
        self.descartada("remota", modalidade="presencial")
        self.descartada("remota", local="São Paulo", descricao="Modelo híbrido, 2 dias remoto. Testes de API.")

    def test_presencial_com_intensificador_descarta(self):
        for frase in ("Modelo de trabalho: 100% presencial", "Regime totalmente presencial", "Atuar de forma híbrida em Osasco"):
            with self.subTest(frase):
                self.descartada("remota", local="Curitiba", descricao=vaga()["descricao"] + "\n" + frase)

    def test_qa_de_atendimento_nao_e_qa_de_software(self):
        self.descartada("Não é vaga de QA", titulo="Quality Assurance (Support)",
                        descricao="Analisar interações com clientes por e-mail e chat.")
        ok = avaliar(titulo="QA Engineer - Customer Support", descricao=vaga()["descricao"] + "\nTestes automatizados com Cypress.")
        self.assertEqual(ok["status"], "nova")
        self.assertEqual(avaliar(titulo="QA Support", descricao="", canal="LinkedIn")["status"], "nova")

    def test_evento_presencial_nao_descarta_vaga_remota(self):
        d = vaga()["descricao"] + "\nTemos um encontro presencial por ano."
        self.assertEqual(avaliar(descricao=d)["status"], "nova")

    def test_sem_informar_modalidade_gera_alerta_grave(self):
        r = avaliar(local="Brasil")
        self.assertTrue(any(a["grave"] and "remota" in a["texto"] for a in r["avisos"]))

    def test_ingles(self):
        base = vaga()["descricao"]
        self.descartada("inglês", descricao=base + "\nInglês avançado.")
        for ok in ("Inglês intermediário é um diferencial.", "Não é necessário inglês fluente.", "Desejável inglês avançado."):
            with self.subTest(ok):
                self.assertEqual(avaliar(descricao=base + "\n" + ok)["status"], "nova")

    def test_pais(self):
        self.descartada("fora do Brasil", pais="PT")
        self.assertEqual(avaliar(pais="BR")["status"], "nova")

    def test_sem_pais_usa_o_local(self):
        for l in ("Barcelona", "Medellín (Remoto)", "Remote - US", "Buenos Aires; Mexico; Peru", "United Arab Emirates"):
            with self.subTest(l):
                self.descartada("fora do Brasil", local=l, modalidade="remoto")
        for l in ("Brazil", "Remoto", "", None, "Rio de Janeiro; São Paulo, Sao Paulo, Brazil", "Mexico; Brazil",
                  "Remote - LATAM", "Londrina, PR"):
            with self.subTest(l):
                self.assertEqual(avaliar(local=l, modalidade="remoto")["status"], "nova")

    def test_pais_informado_vale_mais_que_o_local(self):
        self.assertEqual(avaliar(pais="BR", local="Santiago", modalidade="remoto")["status"], "nova")


class Salario(unittest.TestCase):
    def test_leitura(self):
        casos = {"R$ 8.000,00 a R$ 10.500,00": 10500, "até R$ 9k": 9000, "R$ 12 mil": 12000,
                 "R$ 60/hora": 60 * 168, "VR de R$ 1.200,00": None, "a combinar": None, "R$ 7500": 7500}
        for texto, esperado in casos.items():
            with self.subTest(texto):
                self.assertEqual(maior_salario(texto), esperado)

    def test_limites_exatos_por_nivel_e_contrato(self):
        casos = [("QA Pleno", "PJ", 6000), ("QA Pleno", "CLT", 4000), ("QA Sênior", "PJ", 9000), ("QA Sênior", "CLT", 7000)]
        for titulo, contrato, piso in casos:
            with self.subTest(titulo=titulo, contrato=contrato):
                texto = f"Contrato {contrato}. Testes de API. Testes E2E. Salário R$ {{}}."
                self.assertEqual(avaliar(titulo=titulo, descricao=texto.format(piso))["status"], "nova")
                self.assertEqual(avaliar(titulo=titulo, descricao=texto.format(piso - 1))["status"], "descartada")

    def test_sem_nivel_nem_contrato_usa_o_menor_piso(self):
        self.assertEqual(regras.piso_salarial(CONFIG["pisos"], None, []), 4000)


class Nota(unittest.TestCase):
    def test_requisito_faltando_baixa_a_nota(self):
        com_falta = avaliar(descricao=vaga()["descricao"] + "\nAWS.")
        self.assertLess(com_falta["nota"], avaliar()["nota"])

    def test_desejavel_pesa_menos_que_obrigatorio(self):
        base = vaga()["descricao"]
        self.assertGreater(avaliar(descricao=base + "\nDiferenciais\nAWS")["nota"], avaliar(descricao=base + "\nAWS")["nota"])

    def test_cidade_sem_dizer_se_e_remota_perde_um_ponto(self):
        cheia = avaliar()["nota"]
        for l in ("São Paulo, Brazil", "Belo Horizonte, MG"):
            with self.subTest(l):
                r = avaliar(local=l)
                self.assertEqual(r["nota"], cheia - 1)
                self.assertTrue(any(a["grave"] and "remota" in a["texto"] for a in r["avisos"]))
        for l in ("Brasil", "Brazil", "LATAM", "", None):
            with self.subTest(l):
                self.assertEqual(avaliar(local=l)["nota"], cheia)
        self.assertEqual(avaliar(local="São Paulo", modalidade="remoto")["nota"], cheia)

    def test_alerta_sem_descricao_nao_perde_ponto_pela_cidade(self):
        self.assertEqual(avaliar(local="São Paulo, SP", descricao="", canal="LinkedIn")["nota"],
                         avaliar(local="Remoto", descricao="", canal="LinkedIn")["nota"])

    def test_resposta_do_usuario_muda_a_nota(self):
        d = vaga()["descricao"] + "\nCypress."
        zero, nada, tres = (avaliar({"Cypress": 0}, descricao=d), avaliar(descricao=d), avaliar({"Cypress": 3}, descricao=d))
        self.assertLess(zero["nota"], nada["nota"])
        self.assertLess(nada["nota"], tres["nota"])

    def test_java_nao_confunde_com_javascript_e_c_sharp_funciona(self):
        nomes = {r["nome"] for r in avaliar(descricao="JavaScript, C# e testes de API")["requisitos"]}
        self.assertEqual(nomes, {"C#", "Testes de API"})

    def test_alerta_sem_descricao_tem_nota_preliminar(self):
        r = avaliar(descricao="", canal="LinkedIn")
        self.assertTrue(r["preliminar"])
        self.assertEqual(r["status"], "nova")

    def test_pergunta_so_o_que_esta_parcial_e_sem_resposta(self):
        v = [avaliar(descricao="Cypress, Java, AWS e testes de API")]
        self.assertEqual(regras.perguntas_pendentes(v, PERFIL, {"Java": 2}), ["Cypress"])


class Assunto(unittest.TestCase):
    """O que o título tem de próprio e o anúncio repete precisa estar no currículo."""
    CONHECE = dict(PERFIL, palavras=set("analista de testes na empresa ficticia com kafka".split()))

    def nota(self, titulo, extra, perfil=None, respostas=None):
        return regras.avaliar(vaga(titulo=titulo, descricao=f"{vaga()['descricao']}\n{extra}"), CONFIG, perfil or self.CONHECE, respostas, (), AGORA)

    def test_assunto_fora_do_curriculo_perde_um_ponto_e_avisa(self):
        cheia = self.nota("QA Pleno", "Uso de Salesforce.")["nota"]
        r = self.nota("QA Pleno Salesforce", "Uso de Salesforce.")
        self.assertAlmostEqual(r["nota"], cheia - 1)
        self.assertTrue(any(a["grave"] and "centrada em Salesforce" in a["texto"] for a in r["avisos"]))

    def test_nao_perde_quando_conhece_ou_nao_da_para_saber(self):
        cheia = self.nota("QA Pleno", "Uso de Salesforce.")["nota"]
        sem_curriculo = dict(PERFIL, palavras=set())
        casos = [("QA Pleno Kafka", "Uso de Kafka.", None), ("QA Pleno - Segmento Financeiro", "Clientes do setor financeiro.", None),
                 ("QA Pleno Salesforce", "Outra coisa.", None), ("QA Pleno Salesforce", "Uso de Salesforce.", sem_curriculo)]
        for titulo, extra, perfil in casos:
            with self.subTest(titulo, extra=extra):
                self.assertEqual(self.nota(titulo, extra, perfil)["nota"], cheia)

    def test_habilidade_do_cadastro_ou_resposta_vale_como_conhecer(self):
        avisa = lambda r: any("centrada em" in a["texto"] for a in r["avisos"])
        self.assertTrue(avisa(self.nota("QA Pleno AWS", "Uso de AWS.")))
        self.assertFalse(avisa(self.nota("QA Pleno AWS", "Uso de AWS.", respostas={"AWS": 2})))
        self.assertFalse(avisa(self.nota("QA Pleno Cypress", "Uso de Cypress.")))

    def test_palavras_vem_do_trabalho_e_nao_do_contato(self):
        palavras = cadastro.palavras_do_curriculo(dict(Curriculo.ORIGINAL, nome="Fulano Salesforce", contato=["salesforce@example.com"], resumo=["Testes com Kafka."]))
        self.assertIn("kafka", palavras)
        self.assertNotIn("salesforce", palavras)
        self.assertEqual(cadastro.palavras_do_curriculo(None), set())


class AnuncioInteiro(unittest.TestCase):
    LONGO = "Contratação PJ.\n" + "Buscamos alguém organizado para o nosso time de produto.\n" * 10

    def test_nivel_dito_no_texto(self):
        base = vaga()["descricao"]
        for linha in ("Senioridade: Júnior", "Nível: Estágio", "Nível da vaga: Jr"):
            with self.subTest(linha):
                self.assertIn("Nível", avaliar(titulo="Analista de QA", descricao=f"{base}\n{linha}")["motivo"])
        self.assertEqual(avaliar(titulo="Analista de QA", descricao=f"{base}\nSenioridade: Pleno")["nivel"], "pleno")
        # o título manda, e frase que só cita o nível não conta
        self.assertEqual(avaliar(titulo="QA Pleno", descricao=f"{base}\nSenioridade: Júnior")["status"], "nova")
        self.assertEqual(avaliar(titulo="Analista de QA", descricao=f"{base}\nApoiar analistas de nível júnior do time.")["status"], "nova")

    def test_banco_de_talentos_gera_alerta_grave(self):
        base = vaga()["descricao"]
        tem = lambda r: any(a["grave"] and "Banco de talentos" in a["texto"] for a in r["avisos"])
        for campos in ({"titulo": "[Banco de Talentos] QA Pleno"}, {"titulo": "Pool de Talentos - QA Pleno"}, {"descricao": base + "\nEstamos formando um banco de talentos."}):
            with self.subTest(campos):
                self.assertTrue(tem(avaliar(**campos)))
        self.assertFalse(tem(avaliar(descricao=base + "\nSe não for agora, você fica no nosso banco de talentos.")))

    def test_anuncio_longo_com_um_requisito_que_falta_nao_ganha_o_minimo(self):
        r = avaliar(descricao=self.LONGO + "Experiência com AWS.")
        self.assertEqual((r["status"], r["preliminar"]), ("descartada", False))
        self.assertIn("abaixo da mínima", r["motivo"])

    def test_poucos_requisitos_nao_chegam_ao_topo(self):
        dois = avaliar(descricao=self.LONGO + "Testes de API e E2E.")["nota"]
        cinco = avaliar({"Cypress": 3, "Java": 3, "C#": 3}, descricao=self.LONGO + "Testes de API, E2E, Cypress, Java e C#.")["nota"]
        self.assertLess(dois, cinco)

    def test_anuncio_longo_sem_requisito_reconhecido_fica_para_conferir(self):
        r = avaliar(descricao=self.LONGO)
        self.assertEqual((r["status"], r["nota"], r["preliminar"]), ("nova", 3.0, True))
        textos = [a["texto"] for a in r["avisos"]]
        self.assertTrue(any("Não reconheci" in t for t in textos))
        self.assertFalse(any("curta demais" in t for t in textos))


class Repetidas(unittest.TestCase):
    def test_canal_direto_vence_o_linkedin(self):
        novas, _ = ciclo.separar([vaga(canal="LinkedIn", descricao=""), vaga(canal="Gupy")], [], CONFIG, PERFIL, {}, AGORA)
        self.assertEqual([v["canal"] for v in novas], ["Gupy"])

    def test_troca_linkedin_ja_gravado_por_canal_direto(self):
        antiga = dict(avaliar(canal="LinkedIn", descricao=""), id="1")
        novas, trocas = ciclo.separar([vaga()], [antiga], CONFIG, PERFIL, {}, AGORA)
        self.assertEqual((novas, trocas[0][0], trocas[0][1]["canal"]), ([], "1", "Gupy"))

    def test_site_da_empresa_vence_a_himalayas_que_vence_o_linkedin(self):
        canais = [vaga(canal=c, link=f"https://{i}") for i, c in enumerate(("LinkedIn", "Himalayas", "Site da empresa"))]
        novas, _ = ciclo.separar(canais, [], CONFIG, PERFIL, {}, AGORA)
        self.assertEqual([v["canal"] for v in novas], ["Site da empresa"])
        gravada = dict(avaliar(canal="Himalayas"), id="1")
        for canal, trocas in (("Site da empresa", 1), ("LinkedIn", 0)):
            self.assertEqual(len(ciclo.separar([vaga(canal=canal)], [gravada], CONFIG, PERFIL, {}, AGORA)[1]), trocas)

    def test_nao_mexe_no_que_ja_foi_decidido(self):
        antiga = dict(avaliar(canal="LinkedIn", descricao=""), id="1", status="enviada")
        self.assertEqual(ciclo.separar([vaga()], [antiga], CONFIG, PERFIL, {}, AGORA), ([], []))

    def test_mesmo_texto_em_outra_consultoria(self):
        longo = vaga()["descricao"] + " " + " ".join(f"palavra{i}" for i in range(60))
        novas, _ = ciclo.separar([vaga(descricao=longo), vaga(empresa="Outra", link="https://ex.com/2", descricao=longo)],
                                 [], CONFIG, PERFIL, {}, AGORA)
        self.assertEqual([v["status"] for v in novas], ["nova", "descartada"])

    def test_mesma_empresa_so_repete_se_o_texto_for_quase_identico(self):
        comum = vaga()["descricao"] + " " + " ".join(f"palavra{i}" for i in range(60))
        cartoes = vaga(titulo="QA Sênior | Cartões", descricao=comum + " cartoes credito fatura limite")
        helix = vaga(titulo="QA Sênior | Hélix", link="https://ex.com/2", descricao=comum + " helix plataforma dados interna")
        copia = dict(cartoes, titulo="QA Sênior (Cartões) SP", link="https://ex.com/3")
        novas, _ = ciclo.separar([cartoes, helix, copia], [], CONFIG, PERFIL, {}, AGORA)
        self.assertEqual([v["status"] for v in novas], ["nova", "nova", "descartada"])
        outra, _ = ciclo.separar([cartoes, dict(helix, empresa="Outra")], [], CONFIG, PERFIL, {}, AGORA)
        self.assertEqual(outra[1]["status"], "descartada")


class Fontes(unittest.TestCase):
    def test_robo_nunca_acessa_o_linkedin(self):
        for url in ("https://www.linkedin.com/jobs/view/1/", "https://lnkd.in/abc", "https://linkedin.com"):
            with self.subTest(url), self.assertRaises(fontes.AcessoProibido):
                fontes.baixar(url)
        with self.assertRaises(fontes.AcessoProibido):
            fontes._Redirecionar().redirect_request(None, None, 302, "", {}, "https://br.linkedin.com/x")

    def test_lever(self):
        v, = fontes.ler_lever("CI&T", [{"text": "QA", "hostedUrl": "https://j/1", "country": "BR", "workplaceType": "remote",
                                        "categories": {"location": "Brazil"}, "createdAt": 1767000000000,
                                        "descriptionPlain": "Oi", "lists": [{"text": "Requisitos", "content": "<li>Cypress</li>"}]}])
        self.assertEqual((v["modalidade"], v["pais"]), ("remoto", "BR"))
        self.assertIn("Cypress", v["descricao"])

    def test_greenhouse_com_html_escapado(self):
        v, = fontes.ler_greenhouse("X", {"jobs": [{"title": "QA", "absolute_url": "https://j/1", "location": {"name": "Remoto"},
                                                   "content": "&lt;p&gt;Testes &amp;amp; API&lt;/p&gt;"}]})
        self.assertEqual(v["descricao"], "Testes & API")

    def test_uma_fonte_quebrada_nao_derruba_as_outras(self):
        def obter(url):
            if "ruim" in url:
                raise OSError("fora do ar")
            return url, json.dumps({"jobs": [{"title": "QA", "absolute_url": "https://j/1"}]})
        avisos = []
        vagas = fontes.buscar_portais([{"tipo": "greenhouse", "codigo": c, "empresa": c} for c in ("ruim", "bom")], avisos.append, obter, 0)
        self.assertEqual((len(vagas), len(avisos)), (1, 1))

    def test_empresas_padrao_entram_sem_cadastro_e_sem_repetir(self):
        minha = {"tipo": "greenhouse", "codigo": "VTEX", "empresa": "Meu nome"}
        juntas = empresas.juntar([minha])
        self.assertEqual(len(juntas), len(empresas.PADRAO))
        self.assertEqual(juntas[0], minha)
        self.assertEqual(empresas.juntar(None), empresas.PADRAO)
        self.assertTrue(all(p["tipo"] in fontes.PORTAIS for p in empresas.PADRAO))

    def test_inhire_abre_so_o_que_interessa_e_e_novo(self):
        vaga = lambda i, titulo: {"jobId": i, "displayName": titulo, "workplaceType": "Remote", "location": "BR"}
        pedidos, avisos = [], []

        def obter(url, corpo, cabecalhos):
            pedidos.append((cabecalhos["X-Tenant"], url.removeprefix(fontes._INHIRE)))
            if cabecalhos["X-Tenant"] == "ruim":
                raise OSError("fora do ar")
            if url == fontes._INHIRE:
                return url, json.dumps({"tenantName": "Boa ", "jobsPage": [vaga("1", " QA Pleno"), vaga("2", "Vendedor"), vaga("3", "QA Sênior")]})
            return url, json.dumps({"contractType": ["PJ"], "description": "<p>Testes de API</p>", "publishedAt": "2026-12-20T10:00:00Z"})
        v, = fontes.buscar_inhire(avisos.append, obter, 0, ["ruim", "boa"], lambda t: "QA" in t, {"https://boa.inhire.app/vagas/3/qa-senior"})
        self.assertEqual((v["titulo"], v["empresa"], v["link"], v["modalidade"], v["pais"], v["local"]), ("QA Pleno", "Boa", "https://boa.inhire.app/vagas/1/qa-pleno", "remoto", "BR", "Remoto, Brasil"))
        self.assertEqual(avaliar(**v)["contrato"], "PJ")
        self.assertEqual(pedidos, [("ruim", ""), ("boa", ""), ("boa", "/1")])
        self.assertEqual(len(avisos), 1)
        hibrida = fontes.ler_inhire("boa", "Boa", {**vaga("4", "QA"), "workplaceType": "Hybrid", "location": "São Paulo, SP, BR"})
        self.assertEqual((hibrida["modalidade"], hibrida["local"]), ("hibrido", "São Paulo, SP"))
        self.assertEqual(len(empresas.INHIRE), len(set(empresas.INHIRE)))

    HIMALAYAS = {"title": "QA Pleno", "companyName": "Boa", "applicationLink": "https://himalayas.app/x?utm_source=api",
                 "locationRestrictions": ["Brazil"], "description": "<p>Testes de API</p>", "pubDate": 1798400000,
                 "expiryDate": 1801000000, "currency": "BRL", "salaryPeriod": "monthly", "maxSalary": 9000}

    def ler_himalayas(self, **campos):
        return list(fontes.ler_himalayas({"jobs": [{**self.HIMALAYAS, **campos}]}, AGORA))

    def test_himalayas(self):
        v, = self.ler_himalayas()
        self.assertEqual((v["empresa"], v["pais"], v["modalidade"], v["salario_max"]), ("Boa", "BR", "remoto", 9000))
        self.assertEqual(v["link"], self.HIMALAYAS["applicationLink"])  # a API pede o link sem alteração
        self.assertIsNone(self.ler_himalayas(salaryPeriod="annual")[0]["salario_max"])
        self.assertEqual(self.ler_himalayas(locationRestrictions=["Portugal"])[0]["pais"], "Portugal")
        self.assertEqual(self.ler_himalayas(expiryDate=1798000000), [])

    def test_himalayas_respeita_anuncio_que_se_diz_hibrido(self):
        v, = self.ler_himalayas(description="<p>Modelo de trabalho híbrido em Curitiba</p>")
        self.assertEqual(avaliar(**v)["motivo"], "Não é remota")

    def test_himalayas_le_todas_as_paginas_sem_repetir_e_segue_se_uma_busca_falhar(self):
        pedidos, avisos = [], []

        def obter(url):
            pedidos.append(url)
            if "q=tester" in url:
                raise OSError("fora do ar")
            pagina = url.rsplit("=", 1)[1]
            return url, json.dumps({"limit": 20, "totalCount": 21, "jobs": [
                {**self.HIMALAYAS, "expiryDate": None, "applicationLink": f"https://himalayas.app/{pagina}"}]})
        self.assertEqual(len(fontes.buscar_himalayas(avisos.append, obter, 0)), 2)
        self.assertEqual((len(pedidos), len(avisos)), (7, 1))
        self.assertTrue(all("languages=pt" in p for p in pedidos))

    def test_himalayas_espera_quando_o_site_pede_calma(self):
        pedidos, avisos = [], []

        def obter(url):
            pedidos.append(url)
            if len(pedidos) == 1:
                raise HTTPError(url, 429, "", {}, None)
            return url, json.dumps({"jobs": [{**self.HIMALAYAS, "expiryDate": None}]})
        self.assertEqual(len(fontes.buscar_himalayas(avisos.append, obter, 0, ["QA"], fora=True)), 1)
        self.assertEqual((len(pedidos), avisos), (2, []))
        self.assertNotIn("languages", pedidos[0])

    def test_himalayas_para_se_o_limite_continuar(self):
        pedidos, avisos = [], []

        def obter(url):
            pedidos.append(url)
            raise HTTPError(url, 429, "", {}, None)
        self.assertEqual(fontes.buscar_himalayas(avisos.append, obter, 0, ["QA", "testes", "tester"]), [])
        self.assertEqual((len(pedidos), len(avisos)), (2, 1))

    def test_jobicy_segue_as_paginas_e_so_consulta_se_a_area_usa(self):
        pedidos = []

        def obter(url):
            pedidos.append(url)
            n = len(pedidos)
            return url, json.dumps({"hasMore": n == 1, "nextCursor": "a/b=", "jobs": [
                {"jobTitle": "QA &amp; Tester", "companyName": "Boa", "url": f"https://jobicy.com/jobs/{n}-qa", "jobGeo": "Brazil,  USA",
                 "jobDescription": "<p>Testes</p>", "pubDate": "2026-12-28T03:00:00+00:00"}]})
        vagas = fontes.buscar_jobicy(print, obter, 0, ("qa-testing", "engineering"))
        self.assertEqual([(v["titulo"], v["local"], v["modalidade"]) for v in vagas], [("QA & Tester", "Remoto, Brazil, USA", "remoto")] * 2)
        self.assertIn("geo=brazil&industry=qa-testing,engineering", pedidos[0])
        self.assertTrue(pedidos[1].endswith("cursor=a%2Fb%3D"))
        self.assertEqual(fontes.buscar_jobicy(print, obter, 0), [])
        self.assertEqual(len(pedidos), 2)

    def test_github_le_o_anuncio_e_ignora_antigos_e_mudancas_de_codigo(self):
        base = {"html_url": "https://github.com/x/vagas/issues/1", "created_at": "2026-12-20T00:00:00Z", "labels": [{"name": "PJ"}], "body": "## Vaga\nTestes de **API**"}
        ler = lambda **c: list(fontes.ler_github([{**base, **c}], AGORA))
        v, = ler(title="[Remoto] QA Pleno na Empresa Boa")
        self.assertEqual((v["titulo"], v["empresa"], v["local"], v["modalidade"]), ("QA Pleno", "Empresa Boa", "Remoto", "remoto"))
        self.assertEqual(avaliar(**v)["contrato"], "PJ")
        self.assertEqual(ler(title="[Recife - Híbrido] QA @ Boa")[0]["modalidade"], "hibrido")
        self.assertEqual((ler(title="QA Pleno")[0]["empresa"], ler(title="QA Pleno")[0]["modalidade"]), ("", None))
        self.assertEqual(ler(title="QA", created_at="2026-05-01T00:00:00Z"), [])
        self.assertEqual(ler(title="QA", pull_request={}), [])

    def test_alerta_do_linkedin(self):
        html = """<style>a{}</style><a href="https://www.linkedin.com/comm/jobs/view/123?trk=x"><img></a>
        <a href="https://www.linkedin.com/comm/jobs/view/123?trk=y">QA Sênior</a><p>Empresa Boa · Brasil (Remoto)</p>
        <a href="https://www.linkedin.com/comm/jobs/view/123">Ver vaga</a>
        <a href="https://www.linkedin.com/comm/jobs/view/456">QA Pleno</a><p>Outra · São Paulo (Híbrido)</p>"""
        a, b = fontes.ler_alerta_linkedin(html)
        self.assertEqual((a["titulo"], a["empresa"], a["local"]), ("QA Sênior", "Empresa Boa", "Brasil (Remoto)"))
        self.assertEqual(b["link"], "https://www.linkedin.com/jobs/view/456/")

    def test_pagina_com_dados_estruturados(self):
        ld = {"@type": "JobPosting", "title": "QA Pleno", "hiringOrganization": {"name": "Boa"},
              "jobLocationType": "TELECOMMUTE", "description": "<p>Testes de API</p>"}
        html = f'<script type="application/ld+json">{json.dumps(ld)}</script>'
        v = fontes.completar_pela_pagina(vaga(empresa=""), lambda u: (u, html))
        self.assertEqual((v["empresa"], v["modalidade"], v["descricao"]), ("Boa", "remoto", "Testes de API"))

    def test_email_abre_a_caixa_so_para_leitura(self):
        msg = EmailMessage()
        msg["Subject"], msg["Date"] = "Vagas", "Mon, 28 Dec 2026 08:00:00 -0300"
        msg.set_content("texto")
        msg.add_alternative('<a href="https://www.linkedin.com/jobs/view/9">QA Sênior</a><p>Boa · Remoto</p>', subtype="html")
        chamadas = []

        class Caixa:
            def __init__(self, servidor): pass
            def login(self, *a): pass
            def select(self, pasta, readonly=False):
                chamadas.append(readonly)
                self.pasta = pasta
                return ("OK" if pasta in existentes else "NO"), [b""]
            def search(self, *a): chamadas.append(a); return "OK", [b"1" if self.pasta == com_alerta else b""]
            def fetch(self, n, o): chamadas.append(o); return "OK", [(b"", msg.as_bytes())]
            def logout(self): pass

        conf = {"ativo": True, "servidor": "s", "usuario": "u", "senha_de_app": "p", "remetentes": {"LinkedIn": ["a@linkedin.com"]}}
        # sem a pasta "Vagas" lê só a entrada; com o filtro do Gmail, o alerta está na pasta
        for existentes, com_alerta in ((("INBOX",), "INBOX"), (("INBOX", "Vagas"), "Vagas")):
            with self.subTest(com_alerta):
                v, = fontes.buscar_emails(conf, conectar=Caixa, agora=datetime(2026, 12, 28))
                self.assertEqual(v["titulo"], "QA Sênior")
        self.assertTrue(all(c for c in chamadas if isinstance(c, bool)) and False not in chamadas)
        self.assertIs(chamadas[0], True)
        self.assertIn("26-Dec-2026", chamadas[1])
        self.assertIn("PEEK", chamadas[2])


class Solides(unittest.TestCase):
    """O conector oficial: a busca corta o texto, e o anúncio inteiro é pedido à parte."""
    V = {"id": "1", "titulo": "Analista de Testes Pleno", "empresa": "Boa", "local": "Belo Horizonte/MG", "modalidade": "remoto", "contrato": "PJ", "salario": "Até R$ 9.500,00",
         "pcd": "Não especificado", "publicado_em": "2026-12-20", "link_candidatura": "https://boa.vagas.solides.com.br/vaga/1?applicationSource=x", "descricao": "Testes..."}

    def site(self, vagas, detalhes=None, paginas=1):
        self.pedidos = []

        def obter(url, corpo, cabecalhos):
            pedido = json.loads(corpo)
            if pedido["method"] != "tools/call":
                self.pedidos.append(pedido["method"])
                return url, "" if "id" not in pedido else 'event: message\ndata: {"result": {}}\n'
            nome, dados = pedido["params"]["name"], pedido["params"]["arguments"]
            self.pedidos.append((nome, dados))
            if nome == "buscar_vagas":
                texto = {"total_paginas": paginas, "vagas": vagas}
            elif dados["id"] in (detalhes or {}):
                texto = detalhes[dados["id"]]
            else:
                return url, json.dumps({"result": {"isError": True, "content": [{"text": f"Vaga não encontrada: {dados['id']}"}]}})
            return url, "data:" + json.dumps({"result": {"content": [{"text": json.dumps(texto)}]}})
        return obter

    def test_le_o_anuncio(self):
        v = fontes.ler_solides(self.V)
        self.assertEqual((v["local"], v["salario_max"], v["canal"], v["link"]), ("Remoto, Belo Horizonte - MG", 9500, "Sólides", self.V["link_candidatura"]))
        self.assertEqual(avaliar(**v)["contrato"], "PJ")
        salario = lambda s: fontes.ler_solides({**self.V, "salario": s})["salario_max"]
        self.assertEqual([salario(s) for s in ("Até R$ 10000", "R$ 5.000 a R$ 7.000", "R$ 8000.0", "R$ 50", "Não informado")], [10000, 7000, 8000, None, None])
        pcd = fontes.ler_solides({**self.V, "pcd": "Exclusiva para PCD"})
        self.assertEqual(avaliar(**pcd)["motivo"], "Vaga exclusiva para pessoas com deficiência")

    def test_pede_o_anuncio_inteiro_so_do_que_interessa_e_e_novo(self):
        vagas = [self.V, {**self.V, "id": "2", "titulo": "Vendedor"}, {**self.V, "id": "3", "link_candidatura": "https://boa.vagas.solides.com.br/vaga/3?a=b"}]
        obter = self.site(vagas, {"1": {**self.V, "descricao": "Testes de API completos"}})
        lidas = fontes.buscar_solides(print, obter, 0, ["testes"], [{"jobsType": ["remoto"]}], lambda t: "Testes" in t, {"https://boa.vagas.solides.com.br/vaga/3"}, AGORA)
        self.assertEqual(len(lidas), 3)
        self.assertIn("completos", lidas[0]["descricao"])
        self.assertEqual([p for p in self.pedidos if p[0] == "detalhar_vaga"], [("detalhar_vaga", {"id": "1"})])
        self.assertEqual(self.pedidos[:2], ["initialize", "notifications/initialized"])
        self.assertEqual(self.pedidos[2][1]["jobsType"], ["remoto"])

    def test_para_nos_anuncios_antigos_e_nao_avalia_texto_cortado(self):
        obter = self.site([self.V, {**self.V, "id": "2", "publicado_em": "2026-07-01"}], paginas=9)
        self.assertEqual(fontes.buscar_solides(print, obter, 0, ["testes"], [{}], agora=AGORA), [])  # o anúncio 1 não abriu
        self.assertEqual([p[0] for p in self.pedidos if p[0] == "buscar_vagas"], ["buscar_vagas"])

    def test_diz_quais_encerraram(self):
        link = "https://boa.vagas.solides.com.br/vaga/{}?a=b"
        obter = self.site([], {"1": self.V})
        self.assertEqual(fontes.encerradas_na_solides([link.format(1), link.format(2), "https://outro.com/vaga/3"], print, obter, 0), {link.format(2)})

    def test_presencial_so_nas_cidades_de_quem_quer(self):
        filtros = lambda *cs: cadastro.onde_buscar(cs)["solides"]
        self.assertEqual(filtros(CONFIG), [{"jobsType": ["remoto"]}])
        self.assertEqual(filtros(CONFIG, {"modelos": ["remoto", "hibrido"], "cidade": "Curitiba, PR"}, {"modelos": ["presencial"], "cidade": "Recife/pe"}),
                         [{"jobsType": ["remoto"]}, {"jobsType": ["hibrido", "presencial"], "locations": ["Curitiba - PR", "Recife - PE"]}])
        self.assertEqual(filtros({"modelos": ["presencial"], "cidade": "Curitiba"}), [])


class ConfigurarEmail(unittest.TestCase):
    def rodar(self, aceita):
        class Caixa:
            def __init__(self, servidor): pass
            def login(self, usuario, senha):
                if not aceita:
                    raise imaplib.IMAP4.error("recusado")
            def logout(self): pass

        with tempfile.TemporaryDirectory() as pasta:
            arquivo = Path(pasta) / "config.json"
            arquivo.write_text(json.dumps({"nota_minima": 3, "email": {"ativo": False, "dias": 2}}), encoding="utf-8")
            falas = []
            ok = configurar.configurar_email(arquivo, "voce@exemplo.com", falas.append,
                                             perguntar_senha=lambda _: "abcd efgh ijkl", conectar=Caixa)
            self.assertEqual([f.name for f in Path(pasta).iterdir()], ["config.json"])
            self.assertNotIn("abcd", " ".join(falas))
            return ok, json.loads(arquivo.read_text(encoding="utf-8"))

    def test_salva_so_depois_que_o_gmail_aceita(self):
        ok, config = self.rodar(aceita=True)
        self.assertTrue(ok)
        self.assertEqual(config, {"nota_minima": 3, "email": {"ativo": True, "dias": 2, "usuario": "voce@exemplo.com",
                                                              "senha_de_app": "abcdefghijkl"}})

    def test_le_a_senha_de_um_arquivo(self):
        casos = [("abcd efgh ijkl mnop", "utf-8", "abcdefghijklmnop"), ("abcdefghijklmnop\r\n", "utf-16", "abcdefghijklmnop"),
                 ("Senha de app: abcd efgh ijkl mnop", "utf-8-sig", "abcdefghijklmnop"),
                 ("vagas\nabcd efgh ijkl mnop\n", "utf-8", "abcdefghijklmnop"), ("", "utf-8", ""), ("curta", "utf-8", ""),
                 ("abcd efgh ijkl mnop\nqrst uvwx yzab cdef", "utf-8", "")]
        with tempfile.TemporaryDirectory() as pasta:
            arquivo = Path(pasta) / "senha.txt"
            for texto, codificacao, esperada in casos:
                with self.subTest(texto):
                    arquivo.write_bytes(texto.encode(codificacao))
                    self.assertEqual(configurar.senha_do_arquivo(arquivo), esperada)

    def test_recusa_nao_muda_o_arquivo(self):
        ok, config = self.rodar(aceita=False)
        self.assertFalse(ok)
        self.assertEqual(config, {"nota_minima": 3, "email": {"ativo": False, "dias": 2}})


class ConfigurarBanco(unittest.TestCase):
    def rodar(self, js, aceita=True):
        class Conexao:
            def __init__(self, *a): pass
            def vagas(self):
                if not aceita:
                    raise ErroBanco("400")
                return []

        with tempfile.TemporaryDirectory() as pasta:
            arquivo, app = Path(pasta) / "config.json", Path(pasta) / "config.js"
            arquivo.write_text(json.dumps({"nota_minima": 3}), encoding="utf-8")
            app.write_text(js, encoding="utf-8")
            falas = []
            ok = configurar.configurar_banco(arquivo, app, "voce@exemplo.com", falas.append,
                                             perguntar_senha=lambda _: "segredo ficticio", conectar=Conexao)
            self.assertNotIn("segredo", " ".join(falas))
            return ok, json.loads(arquivo.read_text(encoding="utf-8"))

    JS = 'export const SUPABASE_URL = "https://x.supabase.co";\nexport const SUPABASE_CHAVE_PUBLICA = "publica";\n'

    def test_usa_o_endereco_do_app_e_salva_o_login(self):
        ok, config = self.rodar(self.JS)
        self.assertTrue(ok)
        self.assertEqual(config, {"nota_minima": 3, "supabase": {"url": "https://x.supabase.co", "chave_publica": "publica",
                                                                 "email": "voce@exemplo.com", "senha": "segredo ficticio"}})

    def test_login_recusado_ou_app_sem_endereco_nao_salva(self):
        vazio = 'export const SUPABASE_URL = "";\nexport const SUPABASE_CHAVE_PUBLICA = "";\n'
        for js, aceita in ((self.JS, False), (vazio, True)):
            with self.subTest(aceita=aceita):
                self.assertEqual(self.rodar(js, aceita), (False, {"nota_minima": 3}))


class BancoFalso:
    def __init__(self, vagas=(), pausado=False, respostas=None):
        self._v, self._p, self._r = list(vagas), pausado, respostas or {}
        self.inseridas, self.atualizadas, self.perguntas, self.resumo = [], [], [], None

    def pausado(self): return self._p
    def vagas(self): return self._v
    def respostas(self): return self._r
    def inserir(self, v): self.inseridas += v
    def atualizar(self, i, v): self.atualizadas.append((i, v))
    def perguntar(self, h): self.perguntas += h
    def registrar_rodada(self, r, q): self.resumo = r


class Rodada(unittest.TestCase):
    CONF = dict(CONFIG, portais=[{"tipo": "greenhouse", "codigo": "x", "empresa": "Boa"}])

    @staticmethod
    def obter(url):
        if "himalayas" in url:
            return url, json.dumps({"jobs": []})
        texto = "Contrato PJ. 100% remoto. Testes de API e testes E2E com Cypress."
        return url, json.dumps({"jobs": [{"title": "QA Sênior", "absolute_url": "https://j/1", "content": texto},
                                         {"title": "Vendedor", "absolute_url": "https://j/2", "content": "Vender."}]})

    def rodar(self, banco):
        return ciclo.rodar(banco, self.CONF, PERFIL, lambda *_: None, self.obter, 0)

    def test_grava_so_o_que_interessa_e_pergunta(self):
        b = BancoFalso()
        self.assertEqual(self.rodar(b), {"lidas": 2, "novas": 1, "descartadas": 0})
        self.assertEqual([v["titulo"] for v in b.inseridas], ["QA Sênior"])
        self.assertEqual(b.perguntas, ["Cypress"])

    def test_pausado_nao_faz_nada(self):
        b = BancoFalso(pausado=True)
        self.assertIsNone(self.rodar(b))
        self.assertEqual(b.inseridas, [])

    def test_resposta_nova_refaz_a_nota_do_que_espera_decisao(self):
        b = BancoFalso()
        self.rodar(b)
        b2 = BancoFalso([dict(b.inseridas[0], id="1")], respostas={"Cypress": 4})
        self.rodar(b2)
        self.assertEqual(b2.inseridas, [])
        self.assertGreater(b2.atualizadas[0][1]["nota"], b.inseridas[0]["nota"])


class Encerradas(unittest.TestCase):
    LINK = "https://himalayas.app/companies/boa/jobs/{}?utm_source=api"

    def gravada(self, nome, **campos):
        v = avaliar(titulo=f"QA Sênior {nome}", canal="Himalayas", link=self.LINK.format(nome))
        return {**v, "id": nome, "criada_em": "2026-12-28T12:00:00+00:00", **campos}

    def rodar(self, gravadas, respostas_do_site, na_busca=()):
        self.consultas = []

        def obter(url):
            if "/jobs/api/companies/" in url:
                self.consultas.append(url.rsplit("/", 1)[1])
                codigo = respostas_do_site.get(self.consultas[-1], 200)
                if codigo != 200:
                    raise HTTPError(url, codigo, "", {}, None)
                return url, "{}"
            if "himalayas" in url:
                return url, json.dumps({"jobs": [{"title": f"QA Sênior {n}", "companyName": "Empresa Boa", "applicationLink": self.LINK.format(n),
                                                  "description": vaga()["descricao"]} for n in na_busca]})
            return url, json.dumps({"jobs": []})
        self.banco = BancoFalso(gravadas)
        ciclo.rodar(self.banco, Rodada.CONF, PERFIL, lambda *_: None, obter, 0)
        return {i: v["motivo"] for i, v in self.banco.atualizadas if v["motivo"] == ciclo.ENCERRADA}

    def test_so_sai_a_que_o_site_diz_que_fechou(self):
        fechou = self.rodar([self.gravada(n) for n in ("a", "b", "c", "d")], {"a": 410, "b": 404, "c": 500})
        self.assertEqual(list(fechou), ["a"])
        saiu = dict(self.banco.atualizadas)["a"]
        self.assertEqual((saiu["status"], saiu["descricao"], saiu["requisitos"]), ("descartada", None, []))

    def test_nao_pergunta_pelas_que_estao_na_busca_nem_mexe_no_que_a_pessoa_decidiu(self):
        gravadas = [self.gravada("a"), self.gravada("b", status="aprovada"), self.gravada("c", status="enviada"), self.gravada("d", canal="LinkedIn")]
        self.assertEqual(self.rodar(gravadas, dict.fromkeys("abcd", 410), na_busca=["a"]), {})
        self.assertEqual(self.consultas, [])

    def test_limite_do_site_interrompe_as_consultas(self):
        self.assertEqual(self.rodar([self.gravada(n) for n in "abc"], {"a": 410, "b": 429, "c": 410}), {"a": ciclo.ENCERRADA})
        self.assertEqual(self.consultas, ["a", "b"])

    def test_jobicy_e_github_dizem_se_a_vaga_fechou(self):
        abertas = {"https://api.github.com/repos/x/vagas/issues/1": {"state": "open"}, "https://api.github.com/repos/x/vagas/issues/2": {"state": "closed"},
                   "https://jobicy.com/api/jobs?jobId=10": {"jobs": [{}]}}

        def obter(url):
            if url not in abertas:
                raise HTTPError(url, 404, "", {}, None)
            return url, json.dumps(abertas[url])
        gh, jb = "https://github.com/x/vagas/issues/{}", "https://jobicy.com/jobs/{}-qa"
        self.assertEqual(fontes.encerradas([gh.format(1), gh.format(2), jb.format(10), jb.format(11), "https://outro.com/1"], print, obter, 0),
                         {gh.format(2), jb.format(11)})

    def perguntar(self, respostas, links, portais=()):
        """respostas: {endereço: código de erro ou corpo}. O que não está ali responde 404."""
        def obter(url, corpo=None, cabecalhos=None):
            r = respostas.get(url, 404)
            if isinstance(r, tuple) or isinstance(r, int):
                codigo, texto = r if isinstance(r, tuple) else (r, b"")
                raise HTTPError(url, codigo, "", {}, io.BytesIO(texto))
            return url, json.dumps(r)
        self.falas = []
        return fontes.encerradas_nas_empresas([{"link": l, "empresa": "Boa"} for l in links], portais, self.falas.append, obter, 0)

    def test_pagina_da_empresa_diz_se_a_vaga_fechou(self):
        gh, lv, ash, inh = "https://job-boards.greenhouse.io/boa/jobs/{}", "https://jobs.lever.co/boa/{}", "https://jobs.ashbyhq.com/boa/{}", "https://boa.inhire.app/vagas/{}/qa"
        api = fontes._INHIRE
        respostas = {"https://boards-api.greenhouse.io/v1/boards/boa/jobs/1": {}, "https://api.lever.co/v0/postings/boa/a?mode=json": {},
                     "https://api.ashbyhq.com/posting-api/job-board/boa": {"jobs": [{"jobUrl": ash.format("x")}]},
                     f"{api}/i": {}, f"{api}/j": (404, b'{"message":"Job page not found"}'), f"{api}/k": (404, b'{"message":"Tenant not found"}')}
        fechou = self.perguntar(respostas, [gh.format(1), gh.format(2), lv.format("a"), lv.format("b"), ash.format("x"), ash.format("y"),
                                            inh.format("i"), inh.format("j"), inh.format("k"), "https://outro.example/vaga/1"])
        self.assertEqual(fechou, {gh.format(2), lv.format("b"), ash.format("y"), inh.format("j")})

    def test_pagina_propria_com_numero_do_greenhouse(self):
        link, api = "https://carreiras.example.com/vagas?gh_jid={}", "https://boards-api.greenhouse.io/v1/boards/{}/jobs/{}"
        portais = [{"tipo": "greenhouse", "codigo": c, "empresa": "Boa"} for c in ("boa", "boa2")] + [{"tipo": "greenhouse", "codigo": "z", "empresa": "Outra"}]
        self.assertEqual(self.perguntar({api.format("boa2", 1): {}}, [link.format(1), link.format(2)], portais), {link.format(2)})
        self.assertEqual(self.perguntar({}, [link.format(1)]), set())  # sem saber o código da empresa, a vaga fica
        # todas as vagas têm a mesma página: uma aberta não esconde a que fechou
        gravada = lambda n: {**avaliar(link=link.format(n), canal="Site da empresa", empresa="Boa"), "id": str(n)}
        def obter(url, *_):
            raise HTTPError(url, 404, "", {}, io.BytesIO(b""))
        self.assertEqual(ciclo.procurar_encerradas([gravada(1), gravada(2)], [vaga(link=link.format(1))], print, obter, 0, portais), {link.format(2)})

    def test_na_duvida_a_vaga_da_empresa_fica(self):
        gh, api = "https://job-boards.greenhouse.io/boa/jobs/{}", "https://boards-api.greenhouse.io/v1/boards/boa/jobs/{}"
        self.assertEqual(self.perguntar({api.format(1): 500, api.format(2): 429}, [gh.format(n) for n in (1, 2, 3)]), set())
        self.assertIn("limite de consultas", self.falas[0])
        # uma falha não impede de conferir as outras; três param o site
        for falhas, esperado in ((1, {gh.format(9)}), (3, set())):
            def obter(url):
                raise TimeoutError() if not url.endswith("/9") else HTTPError(url, 404, "", {}, io.BytesIO(b""))
            links = [{"link": gh.format(n)} for n in (*range(falhas), 9)]
            self.assertEqual(fontes.encerradas_nas_empresas(links, (), lambda *_: None, obter, 0), esperado)
        self.assertEqual(self.perguntar({"https://api.ashbyhq.com/posting-api/job-board/boa": 404}, ["https://jobs.ashbyhq.com/boa/1"]), set())

    def test_encerrada_nao_volta_sozinha_mas_volta_se_reabrir(self):
        fechada = ciclo.encerrar(self.gravada("a"))
        self.rodar([fechada], {})
        self.assertEqual((self.consultas, self.banco.atualizadas, self.banco.inseridas), ([], [], []))
        self.rodar([fechada], {}, na_busca=["a"])
        self.assertEqual([(i, v["status"]) for i, v in self.banco.atualizadas], [("a", "nova")])

    def test_app_esconde_a_encerrada(self):
        app = (Path(__file__).parents[1] / "docs" / "dados.js").read_text(encoding="utf-8")
        self.assertIn("|encerrada)", app)
        self.assertEqual(ciclo.ENCERRADA, "Vaga encerrada")


class ServidorFalso(Servidor):
    """Responde como as funções do banco, sem rede. 'quebrada' simula erro só para uma pessoa."""
    def __init__(self, pessoas, vagas=None, quebrada=None):
        self._pessoas, self._vagas, self._quebrada = pessoas, vagas or {}, quebrada
        self.chamadas, self.gravado = [], {}

    def chamar(self, funcao, **dados):
        self.chamadas.append(funcao)
        dados = json.loads(json.dumps(dados))  # só passa o que caberia em um pedido real
        if funcao == "robo_pessoas":
            return self._pessoas
        if funcao == "robo_vagas":
            if dados["pessoa"] == self._quebrada:
                raise ErroBanco("erro com dado de fulana@example.com")
            return self._vagas.get(dados["pessoa"], [])[dados["pular"]:][:500]
        self.gravado[dados["pessoa"]] = dados
        return True


class VariasPessoas(unittest.TestCase):
    PORTAIS = [{"tipo": "greenhouse", "codigo": "x", "empresa": "Boa"}]

    @staticmethod
    def pessoa(codigo, grupos=(), respostas=None, **mudancas):
        linha = {**cadastro.dos_arquivos(CONFIG, PERFIL), **mudancas}
        del linha["curriculo"]  # o banco não envia o currículo ao servidor
        return {"pessoa": codigo, "cadastro": linha, "grupos": list(grupos), "respostas": respostas or {}}

    def rodar(self, servidor):
        self.pedidos, self.registro = [], []

        def obter(url):
            self.pedidos.append(url)
            if "himalayas" in url:
                return url, json.dumps({"jobs": []})
            texto = "Contrato PJ. 100% remoto. Testes de API e testes E2E com Cypress."
            titulos = ("QA Sênior", "QA Júnior", "QA Pleno - exclusiva para mulheres", "Contador Pleno")
            return url, json.dumps({"jobs": [{"title": t, "absolute_url": f"https://j/{i}", "content": f"{texto} {t} {i}" * 3}
                                             for i, t in enumerate(titulos)]})
        return ciclo.rodar_todos(servidor, self.PORTAIS, self.registro.append, obter, 0)

    def novas(self, servidor, pessoa):
        return sorted(v["titulo"] for v in servidor.gravado[pessoa]["novas"] if v["status"] == "nova")

    def test_cada_pessoa_recebe_so_o_que_combina_com_ela(self):
        s = ServidorFalso([self.pessoa("ana", niveis=["junior"]), self.pessoa("bia", grupos=["mulheres"]),
                           self.pessoa("caio", bloqueio=[{"nome": "Boa", "contem": ["boa"]}])])
        self.assertEqual(self.rodar(s), (3, 0))
        self.assertEqual(self.novas(s, "ana"), ["QA Júnior"])
        self.assertIn("QA Pleno - exclusiva para mulheres", self.novas(s, "bia"))
        self.assertNotIn("QA Júnior", self.novas(s, "bia"))
        self.assertEqual(self.novas(s, "caio"), [])

    def test_busca_nos_sites_uma_vez_so_e_nao_le_tabelas(self):
        s = ServidorFalso([self.pessoa(str(n)) for n in range(5)])
        self.rodar(s)
        self.assertEqual(len(self.pedidos), len(set(self.pedidos)))
        self.assertEqual(set(s.chamadas), {"robo_pessoas", "robo_vagas", "robo_gravar"})

    def test_erro_de_uma_pessoa_nao_para_as_outras_nem_vai_para_o_registro(self):
        s = ServidorFalso([self.pessoa("ana"), {"pessoa": "ze", "cadastro": {}, "grupos": [], "respostas": {}}, self.pessoa("bia")],
                          quebrada="ana")
        self.assertEqual(self.rodar(s), (1, 2))
        self.assertEqual(list(s.gravado), ["bia"])
        for segredo in ("ana", "bia", "example.com"):
            self.assertNotIn(segredo, " ".join(self.registro))

    def test_respostas_e_repetidas_sao_de_cada_pessoa(self):
        s = ServidorFalso([self.pessoa("ana"), self.pessoa("bia", respostas={"Cypress": 4})])
        self.rodar(s)
        ana, bia = s.gravado["ana"], s.gravado["bia"]
        self.assertEqual((ana["faltam"], bia["faltam"]), (["Cypress"], []))
        nota = lambda g: next(v["nota"] for v in g["novas"] if v["titulo"] == "QA Sênior")
        self.assertGreater(nota(bia), nota(ana))
        gravadas = [dict(v, id=str(i), criada_em="2026-12-28T12:00:00+00:00") for i, v in enumerate(ana["novas"])]
        s2 = ServidorFalso([self.pessoa("ana"), self.pessoa("caio")], {"ana": gravadas})
        self.rodar(s2)
        self.assertEqual(s2.gravado["ana"]["novas"], [])
        self.assertTrue(s2.gravado["caio"]["novas"])

    def test_vaga_encerrada_sai_para_todos_com_uma_consulta_so(self):
        gravada = Encerradas().gravada("a")
        s = ServidorFalso([self.pessoa("ana"), self.pessoa("bia")], {"ana": [gravada], "bia": [dict(gravada, id="z")]})
        consultas = []

        def obter(url):
            if "/jobs/api/companies/" in url:
                consultas.append(url)
                raise HTTPError(url, 410, "", {}, None)
            return url, json.dumps({"jobs": []})
        self.assertEqual(ciclo.rodar_todos(s, self.PORTAIS, lambda *_: None, obter, 0), (2, 0))
        self.assertEqual(len(consultas), 1)
        for pessoa in ("ana", "bia"):
            self.assertEqual([m["motivo"] for m in s.gravado[pessoa]["mudancas"]], [ciclo.ENCERRADA])

    def test_le_todas_as_paginas_de_vagas(self):
        s = ServidorFalso([], {"ana": [{"n": i} for i in range(1100)]})
        self.assertEqual(len(s.para({"pessoa": "ana"}).vagas()), 1100)

    def test_outra_area_usa_os_proprios_nomes_e_buscas(self):
        contador = self.pessoa("ana", cargo="Contabilidade", termos=["Contador", "Analista contábil"])
        s = ServidorFalso([contador, self.pessoa("bia")])
        self.rodar(s)
        self.assertEqual([v["titulo"] for v in s.gravado["ana"]["novas"]], ["Contador Pleno"])
        self.assertNotIn("Contador Pleno", [v["titulo"] for v in s.gravado["bia"]["novas"]])
        self.assertTrue(any("q=Contador" in u for u in self.pedidos) and any("q=QA&" in u for u in self.pedidos))

    def test_sem_ninguem_nao_consulta_site_nenhum(self):
        self.assertEqual(self.rodar(ServidorFalso([])), (0, 0))
        self.assertEqual(self.pedidos, [])

    def test_servidor_sem_login_avisa_o_que_falta(self):
        with self.assertRaises(SystemExit) as erro:
            rodar_no_servidor({"ROBO_URL": "https://x", "ROBO_SENHA": "segredo"})
        self.assertIn("ROBO_EMAIL", str(erro.exception))
        self.assertNotIn("segredo", str(erro.exception))


class Cadastro(unittest.TestCase):
    """Cada escolha do cadastro muda a regra; sem escolha, vale o padrão."""
    def com(self, mudancas, **campos):
        r = regras.avaliar(vaga(**campos), {**CONFIG, **mudancas}, PERFIL, agora=AGORA)
        return r["motivo"] if r["status"] == "descartada" else "nova"

    def test_nivel(self):
        junior = {"niveis": ["junior"]}
        self.assertEqual(self.com(junior, titulo="QA Júnior"), "nova")
        self.assertEqual(self.com(junior, titulo="QA"), "nova")
        for t in ("QA Sênior", "Coordenador de QA", "Estágio em QA"):
            with self.subTest(t):
                self.assertIn("Nível", self.com(junior, titulo=t))
        self.assertEqual(regras.nivel_da_vaga("QA Jr/Pl/Sr", ["junior", "senior"]), "junior")

    def test_nomes_da_vaga(self):
        self.assertIn("Não é vaga", self.com({"termos": ["SDET"]}, titulo="Tester Pleno"))
        self.assertEqual(self.com({"termos": ["QE (Quality)"]}, titulo="QE Quality Pleno"), "nova")
        self.assertIn("Não é vaga", self.com({"termos": ["QE"]}, titulo="QEX Pleno"))
        so_contexto = {"termos": ["Analista de qualidade"]}
        self.assertEqual(self.com(so_contexto, titulo="Analista de Qualidade Pleno", descricao="Software. Testes de API."), "nova")
        self.assertIn("Não é vaga", self.com(so_contexto, titulo="Analista de Qualidade Pleno", descricao="Alimentos."))

    def test_vaga_de_fora_so_aparece_para_quem_quer(self):
        ingles = "We are looking for you and your team with the best people. " * 5
        for local, daqui, fora in (("Remoto, LATAM, USA", "Vaga internacional", "nova"), ("Remoto, Anywhere", "Vaga internacional", "nova"),
                                   ("Remoto, Mexico", "Vaga fora do Brasil", "Vaga fora do Brasil"), ("Sofia, Bulgaria", "Vaga fora do Brasil", "Vaga fora do Brasil"),
                                   ("São Paulo, Brazil (Remote)", "nova", "nova"), ("Remote", "nova", "nova")):
            with self.subTest(local):
                self.assertEqual(self.com({"ingles": "le", "onde": "brasil"}, local=local, descricao=ingles), daqui)
                self.assertEqual(self.com({"ingles": "le", "onde": "fora"}, local=local, descricao=ingles), fora)
        # anúncio em português é vaga daqui, mesmo que aceite a América Latina toda
        self.assertEqual(self.com({"onde": "brasil"}, local="LATAM", descricao=vaga()["descricao"] + "\nVocê vai trabalhar com uma equipe para os produtos." * 5), "nova")
        r = regras.avaliar(vaga(local="Remoto, LATAM", descricao=ingles), {**CONFIG, "ingles": "le", "onde": "fora"}, PERFIL, agora=AGORA)
        self.assertEqual((r["internacional"], r["modalidade"]), (True, "remoto"))

    def test_vaga_internacional_nao_ocupa_o_banco(self):
        banco, bruta = BancoFalso(), vaga(local="Remoto, LATAM", descricao="We are looking for you and your team with the best people. " * 5)
        ciclo.avaliar_e_gravar(banco, [bruta], [], {}, CONFIG, PERFIL, lambda *_: None)
        self.assertEqual(banco.inseridas, [])

    def test_genero_entre_parenteses_e_nivel_no_meio_nao_atrapalham(self):
        for t in ("Engenheiro(a) de Testes", "Analista Pleno de Testes", "Testador(a) Sênior", "Analista de Homologação e Testes"):
            with self.subTest(t):
                self.assertEqual(self.com({}, titulo=t), "nova")

    def test_gerente_de_contas_nao_e_chefia(self):
        self.assertIsNone(regras.nivel_da_vaga("Gerente de Contas"))
        self.assertEqual(regras.nivel_da_vaga("Gerente de Projetos Sênior"), "senior")
        self.assertEqual(regras.nivel_da_vaga("Gerente de TI"), "fora")

    # área -> (títulos que são dela, títulos parecidos que não são)
    AREAS = {
        "Desenvolvimento de software": (("Desenvolvedor(a) Backend Java", "Pessoa Desenvolvedora Mobile", "Tech Lead"), ("Desenvolvedor de Negócios", "Analista de Testes", "Engenheiro de Dados")),
        "Dados e inteligência artificial": (("Analista de Dados Pleno", "Cientista de Dados", "Engenheiro(a) de IA"), ("Analista de Proteção de Dados", "Técnico de Data Center")),
        "Infraestrutura, nuvem e segurança": (("Analista de Segurança da Informação", "SRE Pleno", "Administrador de Redes"), ("Técnico de Segurança do Trabalho", "Cloud Sales")),
        "Suporte técnico de TI": (("Analista Jr de Suporte", "Técnico de Informática", "Help Desk"), ("Assistente de Vendas",)),
        "Produto e projetos": (("Product Owner", "Gerente de Projetos", "Analista de Processos"), ("Gerente de Projetos de Marketing", "Engenheiro de Obras")),
        "Design e UX": (("UX/UI Designer", "Diretor de Arte", "Editor de Vídeos"), ("Designer Instrucional", "Designer de Interiores")),
        "Marketing e conteúdo": (("Social Media", "Gestor de Tráfego Pago", "Redator"), ("Operador de Telemarketing", "Advogado Redator")),
        "Vendas e comercial": (("Vendedor(a) Interno", "SDR", "Executivo(a) de Contas"), ("Salesforce Developer", "Analista Contábil")),
        "Atendimento e sucesso do cliente": (("Atendente de SAC", "Customer Success Pleno", "Recepcionista"), ("Atendimento Farmácia", "Desenvolvedor")),
        "Administrativo": (("Auxiliar Administrativo", "Secretária Executiva", "Assistente Virtual"), ("Auxiliar Contábil", "Engenheiro Administrativo")),
        "Financeiro e contabilidade": (("Assistente Financeiro", "Contador(a)", "Analista Pleno Fiscal"), ("Desenvolvedor Financeiro",)),
        "Recursos humanos": (("Analista de RH", "Tech Recruiter", "Auxiliar de Departamento Pessoal"), ("Engenheiro de Dados",)),
        "Jurídico": (("Advogado(a) Trabalhista", "Assistente Jurídico"), ("Gerente de Relacionamento Pessoa Jurídica",)),
        "Logística e compras": (("Analista de Logística", "Comprador Pleno", "Auxiliar de Estoque"), ("Engenheiro de Software Logística",)),
        "Saúde": (("Enfermeiro(a)", "Técnico de Enfermagem", "Psicólogo Clínico"), ("Vendedor Hospitalar", "Analista de Dados em Saúde")),
        "Educação": (("Professora de História", "Tutor EAD", "Designer Instrucional"), ("Professor de Vendas", "Coordenador de Segurança")),
        "Engenharia e arquitetura": (("Engenheiro Civil", "Projetista Revit", "Técnico de Segurança do Trabalho"), ("Engenheiro de Software", "Arquiteto de Soluções")),
    }

    def test_cada_area_reconhece_os_proprios_titulos(self):
        self.assertEqual(set(self.AREAS) | {cadastro.CARGO_PADRAO}, set(cadastro.CARGOS))
        for area, (certos, errados) in self.AREAS.items():
            conf = {"cargo": area, "termos": [*cadastro.CARGOS[area]["diretos"], *cadastro.CARGOS[area]["com_contexto"]]}
            for t in certos + errados:
                with self.subTest(f"{area}: {t}"):
                    resultado = self.com(conf, titulo=t, descricao="Contratação PJ.")
                    (self.assertNotIn if t in certos else self.assertIn)("Não é vaga", resultado)

    def test_base_das_areas_esta_completa(self):
        texto = (Path(__file__).parents[1] / "docs" / "areas.js").read_text(encoding="utf-8").split("\nexport default", 1)[1]
        repetidas = []
        base = json.loads(texto, object_pairs_hook=lambda ps: repetidas.extend(k for k, n in Counter(k for k, _ in ps).items() if n > 1) or dict(ps))
        self.assertEqual(repetidas, [])
        for nome, area in base["areas"].items():
            with self.subTest(nome):
                self.assertTrue(area["buscas"] and area["habilidades"])
                self.assertLessEqual(len(area["diretos"]) + len(area.get("com_contexto", {})), 60)  # limite do banco
                self.assertTrue(set(area.get("pacotes", ())) <= set(base["pacotes"]))
                self.assertEqual(bool(area.get("com_contexto")) and not area.get("contexto"), False)
        for grupo in [*base["pacotes"].values(), *(a["habilidades"] for a in base["areas"].values())]:
            for s in (s for lista in grupo.values() for s in lista):
                self.assertEqual(s, normalizar(s))  # sem acento nem pontuação, senão nunca combina

    def test_modelo_e_cidade(self):
        hibrido = {"modelos": ["remoto", "hibrido"], "cidade": "Curitiba, PR"}
        for local, esperado in (("Curitiba (Híbrido)", "nova"), ("Híbrido", "nova"), ("Recife (Híbrido)", "Fora da sua cidade"),
                                ("Remoto", "nova"), ("Curitiba (Presencial)", "Modelo de trabalho fora do que você procura")):
            with self.subTest(local):
                self.assertEqual(self.com(hibrido, local=local), esperado)
        self.assertIn("Modelo", self.com({"modelos": ["presencial"], "cidade": "Curitiba"}, local="Remoto"))

    def test_contrato(self):
        self.assertEqual(self.com({"contratos": ["CLT"]}), "Só contrata PJ")
        self.assertEqual(self.com({"contratos": ["CLT"]}, descricao="CLT ou PJ. Testes de API e E2E."), "nova")

    def test_ingles(self):
        exige, anuncio = vaga()["descricao"] + "\nInglês fluente.", "We are looking for you and your team with the best people " * 5
        for nivel, esperados in (("nao", ("Exige inglês", "Anúncio em inglês")), ("le", ("Exige inglês", "nova")), ("conversa", ("nova", "nova"))):
            with self.subTest(nivel):
                self.assertEqual((self.com({"ingles": nivel}, descricao=exige), self.com({"ingles": nivel}, descricao=anuncio)), esperados)

    def test_piso_vazio_nao_descarta(self):
        texto = "Contrato PJ. Testes de API e E2E. Salário R$ 3.000."
        self.assertEqual(self.com({"pisos": {}}, descricao=texto), "nova")
        self.assertEqual(self.com({"pisos": {"senior": {"PJ": None}}}, descricao=texto), "nova")
        self.assertIn("Salário", self.com({"pisos": {"senior": {"PJ": 5000}}}, descricao=texto))

    def test_vaga_afirmativa(self):
        titulos = {"negras": "QA Pleno - Vaga afirmativa para pessoas negras", "mulheres": "QA Pleno (exclusiva para mulheres)",
                   "50mais": "QA Pleno - Exclusiva 50+", "lgbt": "QA Pleno afirmativa LGBTQIAPN+", "indigenas": "QA Pleno - afirmativa indígenas"}
        for grupo, titulo in titulos.items():
            with self.subTest(grupo):
                self.assertEqual(regras.grupos_da_vaga(titulo), [grupo])
                self.assertEqual(self.com({"grupos": [grupo]}, titulo=titulo), "nova")
                self.assertIn("exclusiva", self.com({"grupos": ["pcd"]}, titulo=titulo))
                self.assertIn("exclusiva", self.com({"grupos": []}, titulo=titulo))
        self.assertEqual(self.com({"grupos": ["pcd"]}), "nova")

    def test_sem_cadastro_valem_os_arquivos(self):
        self.assertEqual(cadastro.aplicar(None, [], CONFIG, PERFIL, {"nome": "x"}), (CONFIG, PERFIL, {"nome": "x"}))

    def test_levar_os_arquivos_ao_banco_nao_muda_nenhuma_nota(self):
        linha = json.loads(json.dumps(cadastro.dos_arquivos(CONFIG, PERFIL)))
        config, perfil, _ = cadastro.aplicar(linha, [], CONFIG, PERFIL)
        for campos in ({}, {"titulo": "QA Jr"}, {"local": "Recife"}, {"empresa": "Acme"}, {"titulo": "QA Pleno", "descricao": "PJ R$ 5.000. Cypress e E2E."}):
            with self.subTest(campos):
                self.assertEqual(regras.avaliar(vaga(**campos), config, perfil, agora=AGORA), avaliar(**campos))

    def test_habilidade_desmarcada_vira_falta_mesmo_com_resposta_e_sai_do_curriculo(self):
        habs = [dict(h, desligada=h["nome"] == "Cypress") for h in PERFIL["habilidades"]]
        linha = dict(cadastro.dos_arquivos(CONFIG, PERFIL), habilidades=habs)
        config, perfil, _ = cadastro.aplicar(linha, [], CONFIG, PERFIL)
        r = regras.avaliar(vaga(descricao="Cypress e testes de API"), config, perfil, {"Cypress": 5}, agora=AGORA)
        self.assertEqual({q["nome"]: q["situacao"] for q in r["requisitos"]}["Cypress"], "falta")
        self.assertEqual(regras.perguntas_pendentes([r], perfil, {}), [])
        self.assertNotIn("Cypress", curriculo.em_html(curriculo.adaptar(Curriculo.ORIGINAL, vaga(), perfil)))

    def test_mudar_o_cadastro_recupera_descartada_mas_nao_repetida(self):
        jr = dict(avaliar(titulo="QA Júnior"), id="1")
        repetida = dict(jr, id="2", motivo="Parece a mesma vaga de Outra")
        mudou = ciclo.reavaliar([jr, repetida], set(), dict(CONFIG, niveis=["junior"]), PERFIL, {}, AGORA)
        self.assertEqual([(i, v["status"]) for i, v in mudou], [("1", "nova")])


class Curriculo(unittest.TestCase):
    ORIGINAL = {
        "nome": "Fulano de Tal", "titulo": "Analista de QA", "contato": ["fulano@example.com"], "resumo": ["Resumo <b>."],
        "competencias": ["Testes manuais", "Testes de API"],
        "ferramentas": [{"grupo": "Gestão", "itens": ["Jira"]}, {"grupo": "Web", "itens": ["Selenium", "Cypress"]}],
        "experiencias": [
            {"empresa": "Nova", "cargo": "QA Sr.", "periodo": "2025 - atual", "texto": ["Fiz testes."],
             "itens": [f"Item {n}" for n in range(8)] + ["Testes E2E"]},
            {"empresa": "Antiga", "cargo": "QA Jr.", "periodo": "2020 - 2024", "texto": [], "itens": ["Testes de API"]}],
        "formacao": ["Faculdade X"]}

    def adaptar(self, **campos):
        return curriculo.adaptar(self.ORIGINAL, vaga(**campos), PERFIL)

    def test_o_que_a_vaga_pede_vem_primeiro(self):
        c = self.adaptar(descricao="Testes de API, E2E e Cypress.")
        self.assertEqual(c["competencias"], ["Testes de API", "Testes manuais"])
        self.assertEqual((c["ferramentas"][0]["grupo"], c["ferramentas"][0]["itens"]), ("Web", ["Cypress", "Selenium"]))
        self.assertEqual(c["experiencias"][0]["itens"][:2], ["Testes E2E", "Item 0"])
        self.assertEqual(len(c["experiencias"][0]["itens"]), curriculo.MAXIMO_DE_ITENS)
        self.assertEqual([e["empresa"] for e in c["experiencias"]], ["Nova", "Antiga"])

    def test_pedido_que_nao_esta_no_curriculo_nao_aparece(self):
        c = self.adaptar(descricao="Exige AWS, Java e testes de API.")
        self.assertNotRegex(curriculo.em_html(c), "AWS|Java")

    def test_barra_texto_novo_e_item_trocado_de_empresa(self):
        c = json.loads(json.dumps(self.ORIGINAL))
        curriculo.conferir(c, self.ORIGINAL)
        c["competencias"].append("AWS")
        with self.assertRaises(curriculo.TextoForaDoOriginal):
            curriculo.conferir(c, self.ORIGINAL)
        c = json.loads(json.dumps(self.ORIGINAL))
        c["experiencias"][1]["itens"].append("Testes E2E")
        with self.assertRaises(curriculo.TextoForaDoOriginal):
            curriculo.conferir(c, self.ORIGINAL)
        c = json.loads(json.dumps(self.ORIGINAL))
        c["experiencias"].pop()
        with self.assertRaises(curriculo.TextoForaDoOriginal):
            curriculo.conferir(c, self.ORIGINAL)

    def test_html_escapa_o_texto(self):
        self.assertIn("Resumo &lt;b&gt;.", curriculo.em_html(self.ORIGINAL))

    def test_gera_so_para_aprovada_e_uma_vez(self):
        def imprimir(texto, destino):
            destino.parent.mkdir(parents=True)
            destino.write_text(texto, encoding="utf-8")

        vagas = [dict(vaga(empresa="A/B: C#"), status="aprovada", chave="abcdef123"), dict(vaga(), status="nova", chave="x")]
        with tempfile.TemporaryDirectory() as pasta:
            gerar = lambda: curriculo.gerar_aprovadas(vagas, self.ORIGINAL, PERFIL, pasta, lambda *_: None, imprimir)
            feito, = gerar()
            self.assertEqual(feito.relative_to(pasta).as_posix(), "a-b-c-analista-de-qa-senior-abcdef/curriculo-fulano-de-tal.pdf")
            self.assertEqual(gerar(), [])

    def test_falha_ao_imprimir_nao_derruba_a_rodada(self):
        def imprimir(*_): raise RuntimeError("sem navegador")
        avisos = []
        with tempfile.TemporaryDirectory() as pasta:
            curriculo.gerar_aprovadas([dict(vaga(), status="aprovada", chave="abc")], self.ORIGINAL, PERFIL, pasta, avisos.append, imprimir)
        self.assertIn("sem navegador", avisos[0])


class Textos(unittest.TestCase):
    def test_idioma(self):
        self.assertTrue(esta_em_ingles("We are looking for you and your team with the best people " * 5))
        self.assertFalse(esta_em_ingles("Buscamos uma pessoa para o time de testes com foco em qualidade " * 5))

    def test_reconhece_a_lingua_do_anuncio(self):
        self.assertEqual(idioma("Você vai trabalhar com uma equipe para os produtos do time. " * 5), "pt")
        self.assertEqual(idioma("El equipo trabaja con los clientes y una red del sector en la región. " * 5), "es")
        self.assertEqual(idioma("You will work with our team and the clients for this product. " * 5), "en")
        self.assertIsNone(idioma("Remoto"))

    def test_limpar_html_ignora_script(self):
        self.assertEqual(limpar_html("<p>a</p><script>x</script><li>b</li>"), "a\nb")


if __name__ == "__main__":
    unittest.main()
