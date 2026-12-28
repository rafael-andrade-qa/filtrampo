"""Funções puras de texto: normalizar, limpar HTML, comparar e ler salários."""
import html
import re
import unicodedata
from html.parser import HTMLParser


def normalizar(texto):
    """Minúsculas, sem acento e com pontuação trocada por espaço."""
    sem_acento = unicodedata.normalize("NFKD", texto or "")
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9+#]+", " ", sem_acento.lower()).strip()


def compactar(texto):
    return normalizar(texto).replace(" ", "")


class _Limpador(HTMLParser):
    BLOCOS = {"p", "br", "li", "div", "h1", "h2", "h3", "h4", "tr", "ul", "ol"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.partes = []
        self._ignorar = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._ignorar += 1
        elif tag in self.BLOCOS:
            self.partes.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._ignorar = max(0, self._ignorar - 1)
        elif tag in self.BLOCOS:
            self.partes.append("\n")

    def handle_data(self, dado):
        if not self._ignorar:
            self.partes.append(dado)


def limpar_html(texto):
    texto = texto or ""
    if "&lt;" in texto:  # o Greenhouse entrega o HTML escapado
        texto = html.unescape(texto)
    leitor = _Limpador()
    leitor.feed(texto)
    linhas = (re.sub(r"[ \t\xa0]+", " ", l).strip() for l in "".join(leitor.partes).split("\n"))
    return "\n".join(l for l in linhas if l)


def frases(texto):
    return [f.strip() for f in re.split(r"[\n;]+|(?<=[.!?])\s+", texto or "") if f.strip()]


def semelhanca(a, b):
    """Jaccard entre as palavras de dois textos (0 a 1)."""
    pa = {p for p in normalizar(a).split() if len(p) > 3}
    pb = {p for p in normalizar(b).split() if len(p) > 3}
    if len(pa) < 25 or len(pb) < 25:  # texto curto demais para comparar
        return 0.0
    return len(pa & pb) / len(pa | pb)


_INGLES = {"the", "and", "you", "with", "our", "for", "will", "are", "your", "this", "we", "have"}
_PORTUGUES = {"de", "para", "com", "voce", "e", "em", "que", "nossa", "uma", "os", "por", "nao"}


def esta_em_ingles(texto):
    palavras = normalizar(texto).split()
    if len(palavras) < 30:
        return False
    ingles = sum(p in _INGLES for p in palavras)
    portugues = sum(p in _PORTUGUES for p in palavras)
    return ingles > portugues


_ESPANHOL = {"el", "los", "las", "con", "y", "una", "del", "en", "nuestro", "nuestra", "trabajo", "al", "su"}


def idioma(texto):
    """'pt', 'en', 'es' ou None se o texto for curto demais para saber."""
    palavras = normalizar(texto).split()
    if len(palavras) < 30:
        return None
    contas = {"pt": _PORTUGUES - {"de", "que", "e"}, "en": _INGLES, "es": _ESPANHOL}
    return max(contas, key=lambda i: sum(p in contas[i] for p in palavras))


_VALOR = re.compile(
    r"R\$\s*(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{2}))?\s*(k\b|mil\b)?\s*(/\s*h\b|/\s*hora|por hora|a hora)?",
    re.I,
)
HORAS_MES = 168


def maior_salario(texto):
    """Maior valor mensal citado, ou None. Valor por hora vira mensal (168 h).

    Valores abaixo de R$ 2.500 são ignorados: quase sempre são benefícios.
    """
    achados = []
    for m in _VALOR.finditer(texto or ""):
        valor = float(m.group(1).replace(".", "")) + float(m.group(2) or 0) / 100
        if m.group(3):
            valor *= 1000
        if m.group(4):
            valor *= HORAS_MES
        if 2500 <= valor <= 80000:
            achados.append(valor)
    return max(achados) if achados else None
