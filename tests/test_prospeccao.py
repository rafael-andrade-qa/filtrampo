"""Prospecção híbrida: o que o Muse achou navegando com a pessoa entra pelas mesmas regras. Sem rede."""
import json
import tempfile
import unittest
from pathlib import Path

from robo import prospeccao

PERFIL = {"habilidades": [{"nome": "Cypress", "sinonimos": ["cypress"], "situacao": "atende", "prova": "Automação com Cypress"}]}
CONFIG = {"niveis": ["pleno", "senior"], "modelos": ["remoto"], "contratos": ["PJ", "CLT"], "ingles": "nao",
          "bloqueio": [], "nota_minima": 3.0, "termos": ["qa"], "area": "qa"}


def vaga(**mudancas):
    base = {"titulo": "Analista de QA Pleno", "empresa": "Empresa Exemplo",
            "link": "https://www.linkedin.com/jobs/view/analista-de-qa-123456/?trackingId=abc",
            "local": "Brasil (remoto)", "descricao": "Testes automatizados com Cypress. Vaga remota, PJ."}
    return {**base, **mudancas}


class Preparar(unittest.TestCase):
    def test_link_do_linkedin_fica_so_com_o_numero_da_vaga(self):
        vagas, recusadas = prospeccao.preparar([vaga()])
        self.assertEqual(vagas[0]["link"], "https://www.linkedin.com/jobs/view/123456/")
        self.assertEqual(vagas[0]["canal"], "LinkedIn")
        self.assertEqual(recusadas, [])

    def test_sem_titulo_sem_https_e_repetida_sao_recusadas(self):
        vagas, recusadas = prospeccao.preparar([
            vaga(), vaga(), vaga(titulo=""), vaga(link="http://example.com/vaga"), "não é vaga"])
        self.assertEqual(len(vagas), 1)
        self.assertEqual(len(recusadas), 4)

    def test_campo_que_a_pagina_nao_diz_fica_none(self):
        vagas, _ = prospeccao.preparar([{"titulo": "QA Sênior", "link": "https://example.com/vaga/1"}])
        self.assertIsNone(vagas[0]["empresa"])
        self.assertIsNone(vagas[0]["salario_max"])


class Importar(unittest.TestCase):
    class Banco:
        def __init__(self):
            self.gravadas = []

        def vagas(self):
            return []

        def respostas(self):
            return {}

        def inserir(self, vagas):
            self.gravadas.extend(vagas)

    def test_importa_avalia_e_nao_importa_duas_vezes(self):
        with tempfile.TemporaryDirectory() as pasta:
            Path(pasta, "prospectadas.json").write_text(json.dumps([vaga()]), encoding="utf-8")
            banco = self.Banco()
            resumo = prospeccao.importar(banco, CONFIG, PERFIL, pasta)
            self.assertEqual(resumo["lidas"], 1)
            self.assertEqual(len(banco.gravadas), 1)
            self.assertTrue(Path(pasta, "prospectadas-importadas.json").exists())
            self.assertIsNone(prospeccao.importar(banco, CONFIG, PERFIL, pasta))

    def test_sem_arquivo_nao_faz_nada_e_json_ruim_avisa(self):
        with tempfile.TemporaryDirectory() as pasta:
            self.assertIsNone(prospeccao.importar(self.Banco(), CONFIG, PERFIL, pasta))
            Path(pasta, "prospectadas.json").write_text("{quebrado", encoding="utf-8")
            self.assertIn("erro", prospeccao.importar(self.Banco(), CONFIG, PERFIL, pasta))


if __name__ == "__main__":
    unittest.main()
