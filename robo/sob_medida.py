"""O currículo de cada vaga, reescrito com IA dentro do que a pessoa já provou, com teto de gasto.

Liga com `ia.json` na pasta privada: {"curriculo_por_vaga": true, "teto_mensal": 10, "avisar_em": 5}. Desligado, sem chave, sem saldo ou com a IA
fora do ar, vale o de sempre: `curriculo.adaptar`, que só reordena e omite. O currículo da pessoa nunca muda aqui.
Só entra a melhoria que passa pela trava `avaliador.novidades`. A trava não entende o sentido: por isso o antes e o depois ficam
em adaptacao.json, junto do PDF, para ela conferir antes de enviar.
"""
import json
from datetime import datetime
from pathlib import Path

from . import avaliador, curriculo, ia

RESERVA = 0.25  # US$: folga para uma chamada, já que o custo só se sabe depois
TETO_PADRAO = 5


def _ler(arquivo):
    try:
        dados = json.loads(arquivo.read_text(encoding="utf-8-sig"))
        return dados if isinstance(dados, dict) else {}
    except (OSError, ValueError):
        return {}


def _gravar(arquivo, dados):
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def ligado(privado):
    return _ler(Path(privado) / "ia.json").get("curriculo_por_vaga") is True


def _mes(agora):
    return f"{agora:%Y-%m}"


def _valor(privado, nome, padrao):
    valor = _ler(Path(privado) / "ia.json").get(nome, padrao)
    return valor if isinstance(valor, (int, float)) and not isinstance(valor, bool) else 0


def gasto(privado, agora=None):
    """Quanto os currículos sob medida já custaram neste mês, em dólar."""
    return _ler(Path(privado) / "gastos-ia.json").get(_mes(agora or datetime.now()), 0)


def saldo(privado, agora=None):
    return _valor(privado, "teto_mensal", TETO_PADRAO) - gasto(privado, agora)


def aviso_de_gasto(privado, agora=None):
    """A frase para o app a partir do valor de `avisar_em`, ou "". Repete em cada vaga até o mês virar."""
    limite, gastou = _valor(privado, "avisar_em", 0), gasto(privado, agora)
    if not ligado(privado) or limite <= 0 or gastou < limite:
        return ""
    reais = lambda n: f"{n:.2f}".replace(".", ",")
    return f"Atenção: os currículos com IA já gastaram US$ {reais(gastou)} de US$ {reais(_valor(privado, 'teto_mensal', TETO_PADRAO))} neste mês."


def _gastar(privado, valor, agora):
    arquivo = Path(privado) / "gastos-ia.json"
    gastos = _ler(arquivo)
    gastos[_mes(agora)] = round(gastos.get(_mes(agora), 0) + valor, 4)
    _gravar(arquivo, gastos)


def reescrever(original, vaga, config, chave, ler=avaliador.humana):
    """(currículo, resumo, custo). Se a nota ATS cair com as mudanças, fica o original."""
    leitura, uso = ler(original, vaga, chave=chave)
    novo = avaliador.aplicar(original, leitura["melhorias"])
    antes, depois = (avaliador.ats(c, vaga, config) for c in (original, novo))
    if depois["nota"] < antes["nota"]:
        novo, depois, leitura = original, antes, dict(leitura, melhorias=[])
    return novo, {"ats_antes": antes["nota"], "ats_depois": depois["nota"], "faltam": depois["faltam"], "custo": uso["custo"],
                  "mudancas": [{c: m[c] for c in ("onde", "original", "sugestao", "motivo")} for m in leitura["melhorias"]],
                  "seguradas": [{c: m[c] for c in ("onde", "sugestao", "novidades")} for m in leitura["a_confirmar"]],
                  "perguntas": [p["pergunta"] for p in leitura["perguntas"]]}, uso["custo"]


def preparar(privado, original, vaga, perfil, config, avisar=print, ler=avaliador.humana, imprimir=None, ler_chave=ia.ler_chave, agora=None):
    """O PDF desta vaga, pronto para anexar. Reaproveita o que já foi feito, para não pagar duas vezes."""
    privado, agora, imprimir = Path(privado), agora or datetime.now(), imprimir or curriculo.imprimir_pdf
    pdf = curriculo.caminho_do_pdf(privado / "curriculos", original, vaga)
    anotado = pdf.with_name("adaptacao.json")
    # O currículo mudou depois? O que foi adaptado do antigo não serve mais.
    guardado = _ler(anotado)
    if guardado and guardado.get("de") == original and pdf.exists():
        return pdf
    if ligado(privado) and (vaga.get("descricao") or "").strip():
        chave = ler_chave(privado)
        if not chave:
            avisar("  Currículo sob medida: falta a chave da API. Vai o adaptado sem IA.")
        elif saldo(privado, agora) < RESERVA:
            avisar("  Currículo sob medida: o teto de gasto do mês acabou. Vai o adaptado sem IA.")
        else:
            try:
                base, resumo, custo = reescrever(original, vaga, config, chave, ler)
                _gastar(privado, custo, agora)
                imprimir(curriculo.em_html(curriculo.adaptar(base, vaga, perfil)), pdf)
                _gravar(anotado, {**resumo, "de": original})
                avisar(f"  Currículo sob medida: ATS {resumo['ats_antes']} → {resumo['ats_depois']}, {len(resumo['mudancas'])} trechos, US$ {custo:.2f}.")
                return pdf
            except ia.ErroIA as erro:
                _gastar(privado, erro.custo, agora)
                avisar(f"  Currículo sob medida: {erro} Vai o adaptado sem IA.")
    if guardado or not pdf.exists():
        imprimir(curriculo.em_html(curriculo.adaptar(original, vaga, perfil)), pdf)
        anotado.unlink(missing_ok=True)
    return pdf


def resumo_da_vaga(pdf):
    """Uma frase para o app, ou "" se a IA não mexeu neste currículo."""
    feito = _ler(Path(pdf).with_name("adaptacao.json"))
    return f"Currículo feito para esta vaga: nota ATS de {feito['ats_antes']} para {feito['ats_depois']}." if feito.get("mudancas") else ""
