"""A exclusão de conta depende de toda tabela apontar para auth.users com "on delete cascade"."""
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


class Exclusao(unittest.TestCase):
    def test_toda_tabela_some_junto_com_a_conta(self):
        tabelas = 0
        for arquivo in (RAIZ / "supabase").glob("*.sql"):
            sql = arquivo.read_text(encoding="utf-8")
            for nome, corpo in re.findall(r"create table (?:if not exists )?([\w.]+)\s*\((.*?)\n\);", sql, re.S | re.I):
                tabelas += 1
                self.assertRegex(corpo, r"(?i)user_id[^\n]*references auth\.users[^\n]*on delete cascade", nome)
        self.assertGreaterEqual(tabelas, 5)

    def test_funcao_exige_login_e_senha_recente(self):
        sql = (RAIZ / "supabase" / "excluir_conta.sql").read_text(encoding="utf-8")
        self.assertIn("where id = auth.uid()", sql)
        self.assertIn("interval '5 minutes'", sql)
        self.assertIn("from public, anon", sql)

    def test_app_sem_internet_tem_todos_os_arquivos(self):
        sw = (RAIZ / "docs" / "sw.js").read_text(encoding="utf-8")
        lista = re.search(r"ARQUIVOS = \[(.*?)\]", sw, re.S).group(1)
        for nome in re.findall(r'"([^"]+)"', lista):
            self.assertTrue((RAIZ / "docs" / nome).exists(), nome)


if __name__ == "__main__":
    unittest.main()
