"""Conversa com a API da Anthropic por HTTP direto, porque o robô só usa a biblioteca padrão.

A chave vem de ANTHROPIC_API_KEY ou de chave-anthropic.txt, na pasta privada. Nunca é impressa nem gravada em registro.
"""
import json
import os
import time
import urllib.error
import urllib.request

_ENDERECO = "https://api.anthropic.com/v1/messages"
VERSAO = "2026-10-21"
ARQUIVO_DA_CHAVE = "chave-anthropic.txt"

# US$ por milhão de tokens (entrada, saída), em dezembro de 2026. Confira em platform.claude.com/docs antes de decidir por custo.
PRECOS = {"claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-6": (2, 10), "claude-opus-5-6": (4, 20)}
PADRAO = "claude-opus-5-6"
MAXIMO_DE_SAIDA = 16000


class ErroIA(Exception):
    def __init__(self, texto, custo=0):
        super().__init__(texto)
        self.custo = custo  # resposta recusada ou cortada também é cobrada


def ler_chave(pasta, ambiente=os.environ):
    arquivo = pasta / ARQUIVO_DA_CHAVE
    return ambiente.get("ANTHROPIC_API_KEY") or (arquivo.read_text(encoding="utf-8-sig").strip() if arquivo.is_file() else "")


def enviar(endereco, corpo, chave):
    pedido = urllib.request.Request(endereco, json.dumps(corpo).encode(), {"content-type": "application/json", "x-api-key": chave, "anthropic-version": VERSAO})
    with urllib.request.urlopen(pedido, timeout=300) as r:
        return json.loads(r.read())


_ERROS = {401: "A chave da API não foi aceita.", 403: "A chave não tem permissão para isso.", 404: "Modelo não encontrado.", 429: "Limite de uso da API atingido.", 529: "A API está sobrecarregada."}


def _tentar(enviar_, endereco, corpo, chave, pausa):
    for vez in range(3):
        try:
            return enviar_(endereco, corpo, chave)
        except urllib.error.HTTPError as erro:
            if vez < 2 and (erro.code == 429 or erro.code >= 500):
                espera = erro.headers.get("retry-after") if erro.headers else None
                time.sleep(min(60, int(espera)) if (espera or "").isdigit() else pausa * 2 ** vez)
                continue
            try:
                detalhe = json.loads(erro.read())["error"]["message"]
            except Exception:
                detalhe = ""
            raise ErroIA(f"{_ERROS.get(erro.code, f'A API respondeu com erro {erro.code}.')} {detalhe}".strip()) from None
        except OSError as erro:
            raise ErroIA(f"Sem conexão com a API ({type(erro).__name__}).") from None


def custo(modelo, uso):
    entrada, saida = PRECOS[modelo]
    return (uso["input_tokens"] * entrada + uso["output_tokens"] * saida) / 1e6


def perguntar(instrucoes, texto, formato, modelo=PADRAO, esforco="medium", chave=None, enviar=enviar, pausa=5):
    """Um pedido com resposta em JSON no formato dado. Devolve (resposta, uso)."""
    if modelo not in PRECOS:
        raise ErroIA(f"Modelo sem preço cadastrado: {modelo}")
    if not chave:
        raise ErroIA("Falta a chave da API. Rode: python -m robo chave-ia")
    corpo = {"model": modelo, "max_tokens": MAXIMO_DE_SAIDA, "system": instrucoes, "messages": [{"role": "user", "content": texto}],
             "output_config": {"effort": esforco, "format": {"type": "json_schema", "schema": formato}}}
    inicio = time.monotonic()
    r = _tentar(enviar, _ENDERECO, corpo, chave, pausa)
    uso = {"modelo": modelo, "entrada": r["usage"]["input_tokens"], "saida": r["usage"]["output_tokens"],
           "custo": custo(modelo, r["usage"]), "segundos": time.monotonic() - inicio}
    if r["stop_reason"] != "end_turn":
        motivos = {"refusal": "A IA recusou o pedido.", "max_tokens": "A resposta foi cortada.", "schema_enforcement_failed": "A resposta veio fora do formato."}
        raise ErroIA(motivos.get(r["stop_reason"], f"Resposta incompleta ({r['stop_reason']})."), uso["custo"])
    try:
        return json.loads([b["text"] for b in r["content"] if b["type"] == "text"][-1]), uso
    except (IndexError, ValueError):
        raise ErroIA("A resposta não pôde ser lida.", uso["custo"]) from None


def contar(instrucoes, texto, formato, modelo, chave, enviar=enviar):
    """Tokens de entrada de um pedido. Não é cobrado e serve para testar a chave."""
    corpo = {"model": modelo, "system": instrucoes, "messages": [{"role": "user", "content": texto}], "output_config": {"format": {"type": "json_schema", "schema": formato}}}
    return _tentar(enviar, _ENDERECO + "/count_tokens", corpo, chave, 5)["input_tokens"]
