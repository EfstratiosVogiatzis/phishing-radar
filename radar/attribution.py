import re
from .config import BRANDS, GLOBAL, TLD2CC

_TOK = re.compile(r"[^a-z0-9]+")


def host_cc(host):
    if host.endswith((".co.uk", ".org.uk", ".gov.uk")):
        return "GB"
    return TLD2CC.get(host.rsplit(".", 1)[-1])


def _hit(kw, tokens, flat):
    return kw in tokens or (len(kw) >= 7 and kw in flat)


def attribute(host, url):
    """Gibt (Zielland, Marke, Art) zurück. Reine Heuristik, siehe README."""
    text = url.lower()
    tokens = set(_TOK.split(text))
    flat = _TOK.sub("", text)
    tcc = host_cc(host)
    strong = [(cc, n) for cc, n, s, _ in BRANDS if any(_hit(k, tokens, flat) for k in s)]
    if strong:
        pick = next((x for x in strong if x[0] == tcc), strong[0])
        return pick[0], pick[1], "brand"
    if tcc:
        weak = [(cc, n) for cc, n, _, w in BRANDS if cc == tcc and any(_hit(k, tokens, flat) for k in w)]
        if weak:
            return weak[0][0], weak[0][1], "brand+tld"
        for kw, name in GLOBAL.items():
            if _hit(kw, tokens, flat):
                return tcc, name, "global+tld"
        return tcc, None, "tld"
    return None, None, None
