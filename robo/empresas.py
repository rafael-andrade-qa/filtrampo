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
_LEVER = {"bv": "Banco BV", "ciandt": "CI&T", "lalamove": "Lalamove", "loadsmart": "Loadsmart", "neon": "Neon", "starkbank": "Stark Bank"}
_ASHBY = {"nubank": "Nubank", "oyster": "Oyster", "Skydropx": "Skydropx"}

PADRAO = [{"tipo": tipo, "codigo": codigo, "empresa": empresa}
          for tipo, lista in (("greenhouse", _GREENHOUSE), ("lever", _LEVER), ("ashby", _ASHBY))
          for codigo, empresa in lista.items()]


def juntar(portais):
    """Empresas do config.json mais as padrão, sem consultar a mesma página duas vezes."""
    unicas = {}
    for p in [*(portais or []), *PADRAO]:
        unicas.setdefault((p.get("tipo"), str(p.get("codigo")).lower()), p)
    return list(unicas.values())
