"""Acesso ao Supabase pela API REST, com o login do próprio usuário (respeita o RLS)."""
import json
import urllib.error
import urllib.parse
import urllib.request

CAMPOS = ("chave", "titulo", "empresa", "link", "canal", "local", "nivel", "contrato", "salario_max",
          "nota", "preliminar", "motivo", "requisitos", "avisos", "status", "descricao", "publicada_em", "modalidade", "internacional")


class ErroBanco(Exception):
    pass


class Banco:
    def __init__(self, url, chave_publica, email, senha):
        self.url, self.chave, self.token = url.rstrip("/"), chave_publica, None
        self._login = {"email": email, "password": senha}
        self._entrar()

    def _entrar(self):
        self.token = None
        self.token = self._pedir("POST", "/auth/v1/token?grant_type=password", self._login)["access_token"]

    def _pedir(self, metodo, caminho, corpo=None, prefer=None, de_novo=True):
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
            if erro.code == 401 and self.token and de_novo:  # a entrada vence em uma hora, e a janela da vaga pode ficar aberta por mais
                self._entrar()
                return self._pedir(metodo, caminho, corpo, prefer, de_novo=False)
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

    def trocar_curriculo(self, esperado, novo):
        """Só troca se o currículo em uso ainda for o esperado. Devolve True se trocou."""
        linha, _ = self.cadastro()
        if not linha or linha.get("curriculo") != esperado:
            return False
        return bool(self._pedir("PATCH", f"/rest/v1/cadastros?user_id=eq.{urllib.parse.quote(linha['user_id'])}", {"curriculo": novo}, "return=representation"))

    def pegar_avaliacao(self):
        """O pedido feito no app, já marcado como em andamento, ou None."""
        linhas = self._pedir("PATCH", "/rest/v1/avaliacoes?situacao=eq.pedida", {"situacao": "fazendo"}, "return=representation")
        return linhas[0] if linhas else None

    def concluir_avaliacao(self, **campos):
        """Se a pessoa pediu outra vez enquanto isso, o pedido novo continua valendo."""
        self._pedir("PATCH", "/rest/v1/avaliacoes?situacao=eq.fazendo", campos, "return=minimal")

    def pegar_candidatura(self):
        """A vaga do pedido mais antigo feito no app, já marcado como em andamento, ou None."""
        linhas = self._pedir("GET", "/rest/v1/candidaturas?select=vaga_id&situacao=eq.pedida&order=pedida_em&limit=1")
        if not linhas:
            return None
        id_ = linhas[0]["vaga_id"]
        # Se a pessoa cancelou nesse meio-tempo, nada volta daqui.
        return id_ if self._pedir("PATCH", f"/rest/v1/candidaturas?vaga_id=eq.{urllib.parse.quote(id_)}&situacao=eq.pedida",
                                  {"situacao": "preenchendo"}, "return=representation") else None

    def situar_candidatura(self, id_, **campos):
        """Só enquanto está em andamento: pedido refeito ou cancelado no app não é alterado."""
        self._pedir("PATCH", f"/rest/v1/candidaturas?vaga_id=eq.{urllib.parse.quote(id_)}&situacao=in.(preenchendo,abrir,conferir,muse)", campos, "return=minimal")

    def guardar_resumo(self, id_, resumo):
        """O que foi respondido, para o app mostrar. Sem a coluna de resumo.sql, a candidatura segue sem ele."""
        try:
            self._pedir("PATCH", f"/rest/v1/candidaturas?vaga_id=eq.{urllib.parse.quote(id_)}", {"resumo": resumo}, "return=minimal")
        except ErroBanco as erro:
            print(f"  O resumo não foi para o app. Já rodou supabase/resumo.sql? ({erro})")

    def soltar_candidaturas(self):
        """Ao começar, nenhuma janela está aberta: o que ficou pela metade não segue em andamento.

        O pedido que espera o Muse continua: o pacote dele está guardado no computador e não depende de janela."""
        self._pedir("PATCH", "/rest/v1/candidaturas?situacao=in.(preenchendo,abrir,conferir)",
                    {"situacao": "parou", "recado": "A busca foi reiniciada no computador antes do envio."}, "return=minimal")

    def respostas(self):
        linhas = self._pedir("GET", "/rest/v1/perguntas?select=habilidade,anos&anos=not.is.null")
        return {l["habilidade"]: l["anos"] for l in linhas}

    def inserir(self, vagas):
        if vagas:
            self._pedir("POST", "/rest/v1/vagas?on_conflict=user_id,chave",
                        [{c: v.get(c) for c in CAMPOS} for v in vagas],
                        "resolution=ignore-duplicates,return=minimal")

    def marcar_enviada(self, id_, quando):
        """Só depois que o site confirmou. Não mexe em vaga que já seguiu adiante."""
        self._pedir("PATCH", f"/rest/v1/vagas?id=eq.{urllib.parse.quote(id_)}&status=eq.aprovada",
                    {"status": "enviada", "enviada_em": quando}, "return=minimal")

    def atualizar_andamento(self, id_, campos):
        """O que a empresa respondeu por e-mail. Só em candidatura que ainda espera resposta."""
        self._pedir("PATCH", f"/rest/v1/vagas?id=eq.{urllib.parse.quote(id_)}&status=in.(enviada,em_analise,entrevista)", campos, "return=minimal")

    def atualizar(self, id_, vaga):
        """Só altera se você ainda não decidiu sobre a vaga."""
        self._pedir("PATCH", f"/rest/v1/vagas?id=eq.{urllib.parse.quote(id_)}&status=in.(nova,descartada)",
                    {c: vaga.get(c) for c in CAMPOS}, "return=minimal")

    def perguntar(self, habilidades):
        if habilidades:
            self._pedir("POST", "/rest/v1/perguntas?on_conflict=user_id,habilidade",
                        [{"habilidade": h} for h in habilidades], "resolution=ignore-duplicates,return=minimal")

    def respostas_prontas(self):
        """{chave: resposta} do que a pessoa já respondeu para candidaturas."""
        return {l["chave"]: l["resposta"] for l in self._pedir("GET", "/rest/v1/respostas?select=chave,resposta&resposta=not.is.null")}

    def candidaturas_do_muse(self):
        """As vagas que esperam o Muse, do pedido mais antigo para o mais novo."""
        return [l["vaga_id"] for l in self._pedir("GET", "/rest/v1/candidaturas?select=vaga_id&situacao=eq.muse&order=pedida_em")]

    def vagas_por_id(self, ids):
        return self._pedir("GET", f"/rest/v1/vagas?select=*&id=in.({','.join(map(urllib.parse.quote, ids))})") if ids else []

    def duvidas(self):
        """As perguntas do Muse sobre uma vaga, respondidas ou não (robo/fila.py)."""
        return self._pedir("GET", "/rest/v1/respostas?select=chave,pergunta,tipo,opcoes,resposta,dispensada&chave=like.vaga:*&order=criada_em")

    def apagar_duvidas(self, vaga_id):
        self._pedir("DELETE", f"/rest/v1/respostas?chave=like.vaga:{urllib.parse.quote(vaga_id)}:*", None, "return=minimal")

    def perguntar_no_app(self, linhas):
        """Pergunta que já está lá, respondida ou não, fica como está."""
        if linhas:
            self._pedir("POST", "/rest/v1/respostas?on_conflict=user_id,chave", linhas, "resolution=ignore-duplicates,return=minimal")

    def guardar_aprendidas(self, respostas):
        """O que ela respondeu no site. Não troca resposta do app nem o que ela preferiu responder a cada vez."""
        for chave, resposta in respostas.items():
            self._pedir("PATCH", f"/rest/v1/respostas?chave=eq.{urllib.parse.quote(chave)}&resposta=is.null&dispensada=is.false",
                        {"resposta": resposta}, "return=minimal")

    def registrar_rodada(self, resumo, quando):
        self._pedir("POST", "/rest/v1/robo?on_conflict=user_id", [{"ultima_rodada": quando, "resumo": resumo}],
                    "resolution=merge-duplicates,return=minimal")


class Servidor(Banco):
    """O login do robô no servidor: não lê tabela nenhuma, só chama as funções de supabase/robo_servidor.sql."""

    def chamar(self, funcao, **dados):
        return self._pedir("POST", f"/rest/v1/rpc/{funcao}", dados)

    def pessoas(self):
        return self.chamar("robo_pessoas")

    def para(self, pessoa):
        return DaPessoa(self, pessoa["pessoa"])


class DaPessoa:
    """O que a rodada grava para uma pessoa. Junta tudo e envia de uma vez, no fim."""

    def __init__(self, servidor, pessoa):
        self._servidor, self._pessoa = servidor, pessoa
        self._novas, self._mudancas, self._faltam = [], [], []

    def vagas(self):
        todas = []
        while True:
            pagina = self._servidor.chamar("robo_vagas", pessoa=self._pessoa, pular=len(todas))
            todas += pagina
            if len(pagina) < 500:
                return todas

    def inserir(self, vagas):
        self._novas += [{c: v.get(c) for c in CAMPOS} for v in vagas]

    def atualizar(self, id_, vaga):
        self._mudancas.append({"id": id_, **{c: vaga.get(c) for c in CAMPOS}})

    def perguntar(self, habilidades):
        self._faltam += habilidades

    def registrar_rodada(self, resumo, _quando):
        """Quem pausou ou excluiu a conta durante a rodada não recebe nada: o banco recusa sem erro."""
        self._servidor.chamar("robo_gravar", pessoa=self._pessoa, novas=self._novas, mudancas=self._mudancas,
                              faltam=self._faltam, novo_resumo=resumo)
