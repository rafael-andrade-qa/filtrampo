"""Empresas consultadas sempre, sem precisar cadastrar. O bloqueio do config.json vale para todas.

Todas responderam na API pública em dezembro de 2026. Para acrescentar outras, use 'portais' no config.json.
"""

_GREENHOUSE = {
    "adyen": "Adyen", "agibank": "Agibank", "airbnb": "Airbnb", "arcoeducacao": "Arco Educação", "arenaim": "Arena.im", "binance": "Binance", "btgpactual": "BTG Pactual",
    "c6bank": "C6 Bank", "clara": "Clara", "coinbase": "Coinbase", "ebanx": "EBANX", "getnet": "Getnet", "gympass": "Wellhub", "ifoodcarreiras": "iFood",
    "ilia": "ília", "incognia": "Incognia", "inter": "Inter", "jusbrasil": "Jusbrasil", "quintoandar": "QuintoAndar",
    "rdstation": "RD Station", "stone": "Stone", "stonepatrocina": "Stone", "sumup": "SumUp", "twilio": "Twilio", "vtex": "VTEX",
    "wildlifestudios": "Wildlife Studios", "xpinc": "XP Inc.",
}
_LEVER = {"bv": "Banco BV", "ciandt": "CI&T", "lalamove": "Lalamove", "loadsmart": "Loadsmart", "neon": "Neon", "starkbank": "Stark Bank", "swile": "Swile"}
_ASHBY = {"belvo": "Belvo", "nubank": "Nubank", "oyster": "Oyster", "Skydropx": "Skydropx", "truelogic": "Truelogic"}

# Página de vagas em https://<código>.inhire.app/vagas. O nome da empresa vem do próprio site.
INHIRE = """alelo alice amaro avenue brq celcoin cielo cobli contaazul contabilizei cora crmbonus cubos dafiti daki db1 deal digix dock dtidigital ecore enjoei esportesdasorte estrelabet
fintalk frameworkdigital frete growdev grupoboticario hotmart involves iteris jump kobe kpmg livelo loggi luby lwsa matera mazzatech mb mjv monest mottu mundiale nava neogrid neoway nexaas nstech
objective olist paipe paytrack pier pitang pravaler premiersoft programmers qitech qive radix rarolabs sanar semantix sicredi skyone solfacil solutis stoque superlogica sympla sysmap truechange
v4company venturus vericode vr warren yandeh zallpy zig zup""".split()

PADRAO = [{"tipo": tipo, "codigo": codigo, "empresa": empresa}
          for tipo, lista in (("greenhouse", _GREENHOUSE), ("lever", _LEVER), ("ashby", _ASHBY))
          for codigo, empresa in lista.items()]


def juntar(portais):
    """Empresas do config.json mais as padrão, sem consultar a mesma página duas vezes."""
    unicas = {}
    for p in [*(portais or []), *PADRAO]:
        unicas.setdefault((p.get("tipo"), str(p.get("codigo")).lower()), p)
    return list(unicas.values())
