"""O anúncio direto ao ponto e o resumo da candidatura, no app de verdade, com dados de exemplo."""
import functools
import http.server
import tempfile
import threading
import unittest
from pathlib import Path

from robo import navegador
from tests.test_candidatura import Quieto, no_app

COM_TITULOS = """Somos apaixonados por transformar vidas e buscamos uma pessoa incrível.
Responsabilidades:
• Planejar testes manuais e automatizados;
• Atividades de apoio ao time de produto em sistemas legados;
Requisitos
Experiência com testes de API;
Proatividade e vontade de aprender;
Requisitos desejáveis
Conhecimento em AWS
Benefícios
💪🏽 TotalPass
Para o seu bem-estar 🚀
Auxílio Creche – Apoio para a educação e o cuidado dos seus filhos até 7 anos
Contrato: CLT
Etapas do processo seletivo
Conversa com a gente"""
SEM_TITULOS = "Empresa líder do setor.\nCriar cenários de testes;\nExecutar testes de regressão;\nExperiência com SQL;\nMulher, venha para o time"
TAREFAS_NOS_REQUISITOS = "Requisitos\nAnalisar requisitos\nElaborar casos de teste\nExecutar testes\nTer experiência com Selenium"
UM_PARAGRAFO = "Quem somos: a empresa. " + "Crescemos muito todos os anos com nossos clientes. " * 12 + "Criar cenários de testes; Documentar os defeitos encontrados; Horário: 9h às 18h"


class Anuncio(unittest.TestCase):
    def test_so_o_que_importa_para_quem_vai_trabalhar(self):
        titulos, soltos, tarefas, paragrafo, vazio = no_app(self, "async (t) => { const m = await import('/anuncio.js'); return t.map(m.resumirAnuncio); }",
                                                            [COM_TITULOS, SEM_TITULOS, TAREFAS_NOS_REQUISITOS, UM_PARAGRAFO, None])
        self.assertEqual(titulos, {"faz": ["Planejar testes manuais e automatizados", "Atividades de apoio ao time de produto em sistemas legados"], "pede": ["Experiência com testes de API"],
                                   "extra": ["Conhecimento em AWS"], "oferece": ["TotalPass", "Auxílio Creche"], "condicoes": ["Contrato: CLT"]})
        self.assertEqual((soltos["faz"], soltos["pede"]), (["Criar cenários de testes", "Executar testes de regressão"], ["Experiência com SQL"]))
        self.assertEqual((tarefas["faz"], tarefas["pede"]), (["Analisar requisitos", "Elaborar casos de teste", "Executar testes"], ["Ter experiência com Selenium"]))
        self.assertEqual((paragrafo["faz"], paragrafo["condicoes"]), (["Criar cenários de testes", "Documentar os defeitos encontrados"], ["Horário: 9h às 18h"]))
        self.assertFalse(any(vazio.values()))


class Telas(unittest.TestCase):
    def test_vaga_resumo_e_resposta_da_empresa(self):
        docs = Path(__file__).parents[1] / "docs"
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as pasta, \
                http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quieto, directory=docs)) as servidor:
            threading.Thread(target=servidor.serve_forever, daemon=True).start()
            try:
                with navegador.Janela(Path(pasta) / "perfil", visivel=False) as janela:
                    pagina, erros = janela.contexto.new_page(), []
                    pagina.on("pageerror", lambda e: erros.append(str(e)))
                    pagina.set_default_timeout(8000)
                    pagina.set_viewport_size({"width": 360, "height": 780})
                    pagina.route("**/config.js", lambda rota: rota.fulfill(content_type="text/javascript", body='export const SUPABASE_URL = "", SUPABASE_CHAVE_PUBLICA = "";'))
                    pagina.goto(f"http://127.0.0.1:{servidor.server_port}/index.html")
                    cabe = lambda: self.assertEqual(pagina.evaluate("[...document.querySelectorAll('main .papel *, .folha *')].filter((e) => !e.closest('.etapas') && e.getBoundingClientRect().right > innerWidth).length"), 0)
                    pagina.locator("button.texto", has_text="QA Sênior").first.click()
                    pagina.get_by_role("button", name="O que oferecem").click()
                    pagina.get_by_text("Plano de saúde").wait_for()
                    self.assertEqual(pagina.get_by_text("transformar vidas").count(), 0)
                    pagina.get_by_role("button", name="Voltar para Vagas").click()
                    pagina.locator("nav").get_by_text("Candidaturas").click()
                    pagina.locator('[data-foco="enviada"]').click()
                    pagina.locator("button.texto", has_text="Empresa H").click()
                    pagina.get_by_text("a etapa muda sozinha").wait_for()
                    self.assertEqual(pagina.get_by_label("Dia e hora").count(), 0, "antes de a empresa chamar, não há o que marcar")
                    pagina.get_by_label("Etapa").select_option("entrevista")
                    pagina.get_by_label("Dia e hora").fill("2030-01-05T14:00")
                    cabe()
                    pagina.get_by_role("button", name="Ver o que foi respondido").click()
                    pagina.get_by_text("Escrita pelo Muse").wait_for()
                    cabe()
                    pagina.get_by_role("button", name="Próxima página").last.click()
                    pagina.get_by_text("Li e aceito a política").wait_for()
                    pagina.locator(".folha .etapa", has_text="Currículo").click()
                    pagina.get_by_text("Antes: Fiz testes de API.").wait_for()
                    self.assertEqual(erros, [])
            except navegador.SemNavegador as erro:
                self.skipTest(str(erro))
            finally:
                servidor.shutdown()


if __name__ == "__main__":
    unittest.main()
