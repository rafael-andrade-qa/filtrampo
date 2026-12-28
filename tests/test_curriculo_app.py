"""O leitor de currículo do app (docs/curriculo.js), rodado num navegador sem janela, e o encaixe com o robô."""
import functools
import html
import http.server
import re
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path

from robo import curriculo

RAIZ = Path(__file__).parents[1]


class _Silencioso(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


class LeitorDoApp(unittest.TestCase):
    def test_leitor_no_navegador(self):
        try:
            navegador = curriculo._navegador()
        except RuntimeError:
            self.skipTest("sem Edge nem Chrome")
        with http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Silencioso, directory=RAIZ)) as servidor, \
                tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as perfil:
            threading.Thread(target=servidor.serve_forever, daemon=True).start()
            try:
                saida = subprocess.run([navegador, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={perfil}", "--virtual-time-budget=5000",
                                        "--dump-dom", f"http://127.0.0.1:{servidor.server_port}/tests/curriculo.html"],
                                       capture_output=True, timeout=45).stdout.decode("utf-8", "replace")
            finally:
                servidor.shutdown()
        achado = re.search(r'<pre id="saida">(.*?)</pre>', saida, re.S)
        self.assertIsNotNone(achado, "o navegador não devolveu a página")
        self.assertRegex(html.unescape(achado.group(1)), r"^OK \d+$")

    def test_formato_do_app_serve_ao_robo(self):
        """As chaves de vazio(), no app, são as que o robô usa para montar o PDF."""
        fonte = (RAIZ / "docs" / "curriculo.js").read_text(encoding="utf-8")
        chaves = re.findall(r"(\w+):", re.search(r"function vazio\(\) \{(.*?)\n\}", fonte, re.S).group(1))
        novo = {c: "" if c in ("nome", "titulo") else [] for c in chaves}
        novo["experiencias"] = [{"empresa": "Empresa X", "cargo": "", "periodo": "", "texto": [], "itens": ["Testes de API"]}]
        vaga = {"titulo": "QA", "descricao": "Testes de API"}
        perfil = {"habilidades": [{"nome": "Testes de API", "sinonimos": ["testes de api"], "situacao": "atende"}]}
        self.assertIn("Testes de API", curriculo.em_html(curriculo.adaptar(novo, vaga, perfil)))


if __name__ == "__main__":
    unittest.main()
