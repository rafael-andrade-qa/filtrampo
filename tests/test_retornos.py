"""As respostas das empresas por e-mail. Sem rede: a caixa de entrada é fictícia."""
import email
import email.policy
import json
import tempfile
import unittest
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path

from robo import retornos as r

AGORA = datetime(2026, 12, 30, 18, tzinfo=timezone.utc)
VAGA = {"id": "v1", "titulo": "QA Pleno", "empresa": "Empresa Exemplo", "status": "enviada", "enviada_em": "2026-12-28T12:00:00+00:00", "entrevista_em": None}


def mensagem(assunto, corpo, de="Empresa Exemplo <vagas@example.com>", ics=None, dia="29", html=False, numero=1):
    m = EmailMessage()
    m["From"], m["Subject"], m["Date"], m["Message-ID"] = de, assunto, f"Tue, {dia} Dec 2026 10:00:00 -0300", f"<{numero}@example.com>"
    m.set_content(corpo, subtype="html" if html else "plain")
    if ics:
        m.add_attachment(ics.encode(), maintype="text", subtype="calendar", filename="convite.ics")
    return email.message_from_bytes(m.as_bytes(), policy=email.policy.default)


ICS = "BEGIN:VCALENDAR\r\nMETHOD:REQUEST\r\nBEGIN:VTIMEZONE\r\nDTSTART:19700101T000000\r\nEND:VTIMEZONE\r\nBEGIN:VEVENT\r\nDTSTART{}\r\nEND:VEVENT\r\nEND:VCALENDAR"


class Leitura(unittest.TestCase):
    def ler(self, *a, **k):
        m = mensagem(*a, **k)
        return r.ler_mensagem(m, m["date"].datetime)

    def test_convite_com_data(self):
        for corpo, quando in (("Vamos agendar uma entrevista para a vaga no dia 05/01 às 14h?", "2027-01-05T14:00:00-03:00"),
                              ("Sua entrevista foi marcada: 5 de janeiro, às 14:30.", "2027-01-05T14:30:00-03:00"),
                              ("Sua entrevista ficou agendada para 30/12/2026 às 9h30", "2026-12-30T09:30:00-03:00")):
            with self.subTest(corpo):
                self.assertEqual(self.ler("Processo seletivo", corpo)["quando"].isoformat(), quando)

    def test_convite_sem_data_certa(self):
        for corpo in ("Qual sua disponibilidade para uma conversa sobre a vaga?", "Podemos agendar uma entrevista em 05/01 às 14h ou 06/01 às 15h?", "Agendar entrevista 45/13 às 14h", "Agendar entrevista: 05/06 às 14h"):
            with self.subTest(corpo):
                self.assertEqual(self.ler("Vaga de QA", corpo), {"tipo": "entrevista", "quando": None})

    def test_convite_de_agenda(self):
        for inicio, quando in ((":20270105T170000Z", "2027-01-05T17:00:00+00:00"), (";TZID=America/Sao_Paulo:20270105T140000", "2027-01-05T14:00:00-03:00")):
            self.assertEqual(self.ler("Entrevista QA", "Segue o convite.", ics=ICS.format(inicio))["quando"].isoformat(), quando)
        self.assertIsNone(self.ler("Entrevista QA", "Vamos marcar a entrevista.", ics=ICS.format(";TZID=Asia/Tokyo:20270105T140000"))["quando"])

    def test_recusa(self):
        for corpo in ("Agradecemos, mas não seguiremos com sua candidatura.", "Decidimos seguir com outros candidatos.", "<p>Optamos por outra profissional para a entrevista.</p>"):
            self.assertEqual(self.ler("Processo seletivo", corpo, html="<p>" in corpo), {"tipo": "recusa", "quando": None}, corpo)

    def test_na_duvida_nada(self):
        for corpo in ("Recebemos sua candidatura! Se avançar, vamos agendar uma entrevista.", "Sua candidatura foi enviada. Avisaremos se não seguirmos.", "Confira nossas ofertas.",
                      "Nova vaga: a empresa está contratando."):
            self.assertIsNone(self.ler("Vaga", corpo), corpo)

    def test_de_qual_vaga(self):
        outra = dict(VAGA, id="v2", titulo="QA Sênior")
        oi = mensagem("Entrevista", "Sobre a vaga de QA Sênior", de="Recrutamento Empresa Exemplo <x@gupy.io>")
        self.assertEqual(r.vaga_do_email(oi, [VAGA, outra])["id"], "v2")
        self.assertIsNone(r.vaga_do_email(mensagem("Entrevista", "Oi"), [VAGA, outra]))
        self.assertIsNone(r.vaga_do_email(mensagem("Entrevista", "A Empresa Exemplo chamou", de="Boletim <x@example.com>"), [VAGA]), "só citada no corpo não basta")
        self.assertIsNone(r.vaga_do_email(mensagem("Entrevista", "Oi", de="x@example.com"), [dict(VAGA, empresa=None)]))


class Caixa(unittest.TestCase):
    def rodar(self, mensagens, vaga=None, **conf):
        self.mudancas, self.pedidos = getattr(self, "mudancas", []), []
        teste = self
        class Imap:
            def __init__(self, servidor): pass
            def login(self, *_): pass
            def select(self, pasta, readonly): teste.assertTrue(readonly); return "OK", []
            def search(self, _, *termos): teste.pedidos.append(termos); return "OK", [b" ".join(str(i + 1).encode() for i in range(len(mensagens)))]
            def fetch(self, n, o_que): teste.assertIn("PEEK", o_que); return "OK", [(b"", mensagens[int(n) - 1].as_bytes())]
            def logout(self): pass
        class Banco:
            def vagas(self): return [dict(vaga or VAGA)]
            def atualizar_andamento(self, id_, campos): teste.mudancas.append((id_, campos))
        return r.procurar(Banco(), {"ativo": True, "servidor": "s", "usuario": "u", "senha_de_app": "x", **conf}, self.privado, lambda *_: None, Imap, AGORA)

    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.privado = Path(pasta.name)

    def test_marca_a_entrevista_uma_vez_so_e_nao_guarda_o_email(self):
        convite = mensagem("Vaga de QA", "SEGREDO. Sua entrevista foi marcada: 05/01 às 14h.")
        self.assertEqual((self.rodar([convite]), self.rodar([convite])), (1, 0))
        self.assertEqual(self.mudancas, [("v1", {"status": "entrevista", "entrevista_em": AGORA.isoformat(), "proximo": "Entrevista: veja o e-mail de 29/12", "compromisso_em": "2027-01-05T14:00:00-03:00"})])
        self.assertEqual(self.pedidos[0], ("SINCE", "25-Dec-2026", "FROM", '"Empresa"'))
        self.assertNotIn("SEGREDO", (self.privado / "retornos.json").read_text(encoding="utf-8"))

    def test_recusa_encerra(self):
        self.rodar([mensagem("Processo", "Não seguiremos com sua candidatura.")])
        self.assertEqual(self.mudancas, [("v1", {"status": "encerrada", "proximo": "A empresa não seguiu (e-mail de 29/12)"})])

    def test_email_antigo_quebrado_ou_vaga_nao_enviada_nao_muda_nada(self):
        recusa = "Não seguiremos com sua candidatura."
        quebrada = email.message_from_string("Subject: Empresa Exemplo\n\nvaga", policy=email.policy.default)
        self.assertEqual(self.rodar([quebrada, mensagem("Processo", recusa, dia="27")]), 0)
        self.assertEqual(self.rodar([mensagem("Processo", recusa, numero=2)], dict(VAGA, status="nova", enviada_em=None)), 0)
        self.assertEqual(self.rodar([mensagem("Processo", recusa, numero=3)], retornos=False), 0)
        self.assertEqual(self.mudancas, [])


if __name__ == "__main__":
    unittest.main()
