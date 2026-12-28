"""Acesso ao Supabase pela API REST, com o login do próprio usuário (respeita o RLS)."""
import json
import urllib.error
import urllib.parse
import urllib.request

CAMPOS = ("chave", "titulo", "empresa", "link", "canal", "local", "nivel", "contrato", "salario_max",
          "nota", "preliminar", "motivo", "requisitos", "avisos", "status", "descricao", "publicada_em")


class ErroBanco(Exception):
    pass


class Banco:
    def __init__(self, url, chave_publica, email, senha):
        self.url, self.chave, self.token = url.rstrip("/"), chave_publica, None
        self.token = self._pedir("POST", "/auth/v1/token?grant_type=password",
                                 {"email": email, "password": senha})["access_token"]

    def _pedir(self, metodo, caminho, corpo=None, prefer=None):
        cab = {"apikey": self.chave, "Content-Type": "application/json"}
        if self.token:
            cab["Authorization"] = f"Bearer {self.token}"
        if prefer:
            cab["Prefer"] = prefer
        dados = json.dumps(corpo).encode() if corpo is not None else None
        pedido = urllib.request.Request(self.url + caminho, dados, cab, method=metodo)
        try:
            with urllib.request.urlopen(pedido, timeout=30) as r:
                texto = r.read().decode()
        except urllib.error.HTTPError as erro:
            raise ErroBanco(f"{metodo} {caminho.split('?')[0]}: {erro.code} {erro.read().decode()[:300]}") from None
        return json.loads(texto) if texto else None

    def pausado(self):
        linhas = self._pedir("GET", "/rest/v1/robo?select=pausado")
        return bool(linhas and linhas[0]["pausado"])

    def vagas(self):
        todas, passo = [], 500
        while True:
            pagina = self._pedir("GET", f"/rest/v1/vagas?select=*&order=criada_em.desc,id&limit={passo}&offset={len(todas)}")
            todas += pagina
            if len(pagina) < passo:
                return todas

    def cadastro(self):
        """(cadastro ou None, grupos de vagas afirmativas)."""
        linhas = self._pedir("GET", "/rest/v1/cadastros?select=*")
        grupos = self._pedir("GET", "/rest/v1/vagas_afirmativas?select=grupos")
        return (linhas[0] if linhas else None), (grupos[0]["grupos"] if grupos else [])

    def criar_cadastro(self, linha):
        """Nunca troca um cadastro que já existe. Devolve True se criou."""
        return bool(self._pedir("POST", "/rest/v1/cadastros?on_conflict=user_id", [linha],
                                "resolution=ignore-duplicates,return=representation"))

    def respostas(self):
        linhas = self._pedir("GET", "/rest/v1/perguntas?select=habilidade,anos&anos=not.is.null")
        return {l["habilidade"]: l["anos"] for l in linhas}

    def inserir(self, vagas):
        if vagas:
            self._pedir("POST", "/rest/v1/vagas?on_conflict=user_id,chave",
                        [{c: v.get(c) for c in CAMPOS} for v in vagas],
                        "resolution=ignore-duplicates,return=minimal")

    def atualizar(self, id_, vaga):
        """Só altera se você ainda não decidiu sobre a vaga."""
        self._pedir("PATCH", f"/rest/v1/vagas?id=eq.{urllib.parse.quote(id_)}&status=in.(nova,descartada)",
                    {c: vaga.get(c) for c in CAMPOS}, "return=minimal")

    def perguntar(self, habilidades):
        if habilidades:
            self._pedir("POST", "/rest/v1/perguntas?on_conflict=user_id,habilidade",
                        [{"habilidade": h} for h in habilidades], "resolution=ignore-duplicates,return=minimal")

    def registrar_rodada(self, resumo, quando):
        self._pedir("POST", "/rest/v1/robo?on_conflict=user_id", [{"ultima_rodada": quando, "resumo": resumo}],
                    "resolution=merge-duplicates,return=minimal")
