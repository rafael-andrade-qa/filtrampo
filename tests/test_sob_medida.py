"""O currículo de cada vaga com IA: a trava, o teto de gasto e o que fazer quando a IA falha. Sem rede e sem gastar."""
import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from robo import curriculo, ia, sob_medida

ORIGINAL = {"nome": "Pessoa Exemplo", "titulo": "Analista de QA", "contato": ["pessoa@exemplo.com"], "resumo": ["Testes de API e automação."],
            "competencias": ["Testes de API"], "ferramentas": [{"grupo": "Testes", "itens": ["Cypress"]}],
            "experiencias": [{"empresa": "Empresa Um", "cargo": "Analista de QA", "periodo": "2022 - Atual", "texto": [], "itens": ["Fiz testes de API."]}], "formacao": ["Sistemas"]}
VAGA = {"titulo": "QA Pleno", "empresa": "Empresa Exemplo", "chave": "a" * 40, "descricao": "Requisitos: testes de API e automação de testes."}


def leitura(*melhorias, custo=0.05):
    pedidos = []
    def ler(c, vaga, chave=None):
        pedidos.append(chave)
        return ({"melhorias": [{"onde": o, "original": "x", "sugestao": s, "motivo": "m"} for o, s in melhorias], "a_confirmar": [], "perguntas": []}, {"custo": custo})
    ler.pedidos = pedidos
    return ler


class SobMedida(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.privado, self.impressos, self.avisos = Path(pasta.name), [], []
        self.ligar()

    def ligar(self, **mudar):
        (self.privado / "ia.json").write_text(json.dumps({"curriculo_por_vaga": True, "teto_mensal": 1, **mudar}), encoding="utf-8")

    def preparar(self, ler, original=ORIGINAL, vaga=VAGA, chave="k", agora=datetime(2026, 12, 30)):
        def imprimir(html, destino):
            self.impressos.append(html)
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_text("pdf", encoding="utf-8")
        return sob_medida.preparar(self.privado, original, vaga, {"habilidades": []}, {}, self.avisos.append, ler, imprimir, lambda _: chave, agora)

    def test_reescreve_uma_vez_e_guarda_o_antes_e_o_depois(self):
        ler = leitura(("experiencias.0.itens.0", "Testes de API do começo ao fim."))
        pdf = self.preparar(ler)
        self.assertEqual(self.preparar(ler), pdf)
        self.assertEqual((len(ler.pedidos), len(self.impressos)), (1, 1), "não paga duas vezes")
        self.assertIn("do começo ao fim", self.impressos[0])
        self.assertIn("nota ATS de", sob_medida.resumo_da_vaga(pdf))
        self.assertEqual(json.loads((self.privado / "gastos-ia.json").read_text(encoding="utf-8")), {"2026-12": 0.05})
        self.assertEqual(ORIGINAL["experiencias"][0]["itens"], ["Fiz testes de API."])
        self.preparar(ler, dict(ORIGINAL, resumo=["Outro resumo."]))
        self.assertEqual(len(ler.pedidos), 2, "o currículo mudou: o adaptado do antigo não serve")

    def test_fato_novo_nunca_entra(self):
        with self.assertRaises(ValueError):
            self.preparar(leitura(("experiencias.0.itens.0", "Testes de API com Playwright desde 2015.")))
        self.assertEqual(self.impressos, [])

    def test_sem_ligar_sem_chave_sem_saldo_ou_sem_anuncio_vai_o_de_sempre(self):
        ler = leitura()
        for vez, (mudar, resto) in enumerate((({"curriculo_por_vaga": False}, {}), ({}, {"chave": ""}), ({"teto_mensal": 0.1}, {}), ({"teto_mensal": "muito"}, {}), ({}, {"vaga": dict(VAGA, descricao="")}))):
            self.ligar(**mudar)
            pdf = self.preparar(ler, **{"vaga": dict(VAGA, chave=str(vez) * 40), **resto} if "vaga" not in resto else resto)
            self.assertTrue(pdf.exists())
            self.assertEqual(sob_medida.resumo_da_vaga(pdf), "")
        self.assertEqual(ler.pedidos, [])

    def test_ia_fora_do_ar_nao_para_a_candidatura_e_o_gasto_conta(self):
        def falha(*_, **__): raise ia.ErroIA("A API está sobrecarregada.", 0.02)
        self.assertTrue(self.preparar(falha).exists())
        self.assertAlmostEqual(sob_medida.saldo(self.privado, datetime(2026, 12, 30)), 0.98)
        self.assertEqual(sob_medida.saldo(self.privado, datetime(2027, 1, 1)), 1, "mês novo, teto novo")

    def test_avisa_a_partir_do_valor_pedido(self):
        self.ligar(teto_mensal=10, avisar_em=5)
        dia = datetime(2026, 12, 30)
        for gasto, aviso in ((4.99, ""), (5, "Atenção: os currículos com IA já gastaram US$ 5,00 de US$ 10,00 neste mês.")):
            (self.privado / "gastos-ia.json").write_text(json.dumps({"2026-12": gasto}), encoding="utf-8")
            self.assertEqual(sob_medida.aviso_de_gasto(self.privado, dia), aviso)
        self.assertEqual(sob_medida.aviso_de_gasto(self.privado, datetime(2027, 1, 1)), "")
        self.ligar(teto_mensal=10)
        self.assertEqual(sob_medida.aviso_de_gasto(self.privado, dia), "", "sem o valor, não avisa")

    def test_se_a_nota_cair_fica_o_original(self):
        novo, resumo, _ = sob_medida.reescrever(ORIGINAL, VAGA, {}, "k", leitura(("titulo", "Sistemas"), ("experiencias.0.itens.0", "Sistemas.")))
        self.assertEqual((novo, resumo["mudancas"], resumo["ats_antes"]), (ORIGINAL, [], resumo["ats_depois"]))


if __name__ == "__main__":
    unittest.main()
