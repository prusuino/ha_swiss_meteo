"""Finding a place under another name than the one in the MeteoSwiss list.

The forecast points carry one name each, in the language of the place:
Genève, Neuchâtel, Murten. Many Swiss places have a name in the other
national languages or in English as well, and people type the one they
know. `EXONYMS` lists those names for the places that have them; the
search also compares without accents and with ae/oe/ue for the umlauts,
and reads Sankt, Saint, San and Santa as the list writes them (St., Sta.).

A name is listed only where it is in current use and stands for one
place (Glion is Ilanz in Romansh, and a village above Montreux: not listed); old German names of French-speaking towns that nobody types any
more are left out. Names the list itself contains (Biel/Bienne,
Disentis/Mustér) need no entry.
"""
from __future__ import annotations

import re
import unicodedata

from .const import POINT_TYPE_POSTAL
from .ogd import Point

_MAX_MATCHES = 12  # places a search offers

# name in the MeteoSwiss point list -> the place's other names
EXONYMS: dict[str, tuple[str, ...]] = {
    # cantonal capitals and cities
    "Zürich": ("Zurigo", "Turitg"),
    "Bern": ("Berne", "Berna"),
    "Basel": ("Bâle", "Basilea", "Basle"),
    "Genève": ("Genf", "Ginevra", "Geneva"),
    "Lausanne": ("Losanna",),
    "Luzern": ("Lucerne", "Lucerna"),
    "St. Gallen": ("Saint-Gall", "San Gallo", "Son Gagl"),
    "Chur": ("Coire", "Coira", "Cuira"),
    "Fribourg": ("Freiburg", "Friburgo"),
    "Neuchâtel": ("Neuenburg",),
    "Sion": ("Sitten",),
    "Delémont": ("Delsberg",),
    "Solothurn": ("Soleure", "Soletta"),
    "Schaffhausen": ("Schaffhouse", "Sciaffusa"),
    "Bellinzona": ("Bellenz", "Bellinzone"),
    "Glarus": ("Glaris", "Glarona"),
    "Schwyz": ("Schwytz", "Svitto"),
    "Zug": ("Zoug", "Zugo"),
    "Winterthur": ("Winterthour",),
    "Thun": ("Thoune",),
    # the language border: Bern, Fribourg, Jura
    "Murten": ("Morat",),
    "Kerzers": ("Chiètres",),
    "Ins": ("Anet",),
    "Erlach": ("Cerlier",),
    "Twann": ("Douanne",),
    "Ligerz": ("Gléresse",),
    "La Neuveville": ("Neuenstadt",),
    "Düdingen": ("Guin",),
    "Plaffeien": ("Planfayon",),
    "Jaun": ("Bellegarde",),
    "Gruyères": ("Greyerz",),
    "Porrentruy": ("Pruntrut",),
    # Valais
    "Sierre": ("Siders",),
    "Martigny": ("Martinach",),
    "Visp": ("Viège",),
    "Brig": ("Brigue",),
    "Leuk": ("Loèche",),
    "Leukerbad": ("Loèche-les-Bains",),
    "Salgesch": ("Salquenen",),
    "Raron": ("Rarogne",),
    # Graubünden
    "Scuol": ("Schuls",),
    "St. Moritz": ("San Murezzan",),
    "Samedan": ("Samaden",),
    "Pontresina": ("Puntraschigna",),
    "Poschiavo": ("Puschlav",),
    "Trun": ("Truns",),
    "Thusis": ("Tusaun",),
    "Davos": ("Tavau",),
    "Maloja": ("Maloggia",),
    "Mesocco": ("Misox",),
}

_DIGRAPHS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue"})
_SAINT = re.compile(r"\b(?:sankt|saint|san|st)\b")
_SAINTE = re.compile(r"\b(?:santa|sainte|sta|ste)\b")


def _plain(text: str) -> str:
    """Lower case without accents and punctuation, saints as the list writes them."""
    text = unicodedata.normalize("NFKD", text.lower().replace("ß", "ss"))
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[^a-z0-9]+", " ", text).strip()
    return _SAINTE.sub("sta", _SAINT.sub("st", text))


def spellings(name: str) -> tuple[str, ...]:
    """The forms a name is compared in: without accents, and with ae, oe
    and ue for the umlauts where it has any."""
    plain = _plain(name)
    digraphs = _plain(name.lower().translate(_DIGRAPHS))
    return (plain,) if digraphs == plain else (plain, digraphs)


def plain_query(text: str) -> str:
    """What the user typed, in the form the names are compared in."""
    return _plain(text)


_BY_EXONYM: dict[str, str] = {_plain(other): _plain(name) for name, others in EXONYMS.items() for other in others}


def named_otherwise(query: str) -> set[str]:
    """The list names (in compared form) of the places that have another
    name starting with the query. Three letters at least, so that a first
    letter does not bring up half of Switzerland."""
    if len(query) < 3:
        return set()
    return {name for other, name in _BY_EXONYM.items() if other.startswith(query)}


def search_points(points: list[Point], text: str) -> list[Point]:
    """The points whose postal code or name matches the text: postal code
    prefix first, then the place of exactly that name, then names starting
    with the text, then names containing it. The text may also be '8001 Zürich' style; the postal code alone
    decides then. Names are compared without accents (Geneve, Zuerich),
    and a place is also found under its name in another national language
    or in English (Genf, Ginevra, Geneva: see place_names.py)."""
    typed = " ".join(text.split())
    if not typed:
        return []
    first = typed.split(" ", 1)[0]
    plz = first if first.isdigit() else ""
    name_q = plain_query(typed[len(first):] if plz else typed)
    if not plz and not name_q:
        return []
    others = named_otherwise(name_q)

    def rank(point: Point) -> int:
        """1: the name is the text, or the place the text names in another
        language, 2: the name starts with the text, 3: it contains the
        text, 0: no match."""
        forms = spellings(point.name or "")
        if name_q in forms or any(forms[0] == other or forms[0].startswith(other + " ") for other in others):
            return 1
        if any(form.startswith(name_q) for form in forms):
            return 2
        return 3 if any(name_q in form for form in forms) else 0

    tiers: tuple[list[Point], list[Point], list[Point], list[Point]] = ([], [], [], [])
    for p in points:
        code = str(p.postal_code or "")
        if plz:
            if code.startswith(plz) and (not name_q or rank(p)):
                tiers[0].append(p)
            continue
        if found := rank(p):
            tiers[found].append(p)
    # places (postal-code centres) before stations and mountain points within each tier
    out = [p for tier in tiers for p in sorted(tier, key=lambda p: (p.point_type != POINT_TYPE_POSTAL, str(p.postal_code or ""), p.name or ""))]
    if plz and not out and len(plz) >= 3:
        # no such postal code in the list (3000 Bern has only its delivery
        # districts 3004…): offer the numerically nearest codes of the area
        target = int(plz.ljust(4, "0")[:4])
        near = [p for p in points if str(p.postal_code or "").isdigit() and str(p.postal_code)[:2] == plz[:2] and (not name_q or rank(p))]
        near.sort(key=lambda p: (abs(int(p.postal_code) - target), p.name or ""))
        out = near
    return out[:_MAX_MATCHES]
