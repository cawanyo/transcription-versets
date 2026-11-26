"""Détection des références bibliques citées explicitement dans un texte français.

Exemples reconnus :
  « Jean 3:16 », « Jean 3, 16 », « Jean chapitre 3 verset 16 »,
  « Jean trois seize », « Romains 8 versets 28 à 30 », « Psaume 23 »,
  « la première épître aux Corinthiens chapitre 13 »,
  « au chapitre 3 de l'évangile de Jean, verset 16 »,
  « le verset 16 du chapitre 3 de Jean ».
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

# ---------------------------------------------------------------------------
# Livres : (numéro 1..66, nom affiché)
# ---------------------------------------------------------------------------
BOOK_NAMES = [
    "Genèse", "Exode", "Lévitique", "Nombres", "Deutéronome", "Josué", "Juges", "Ruth",
    "1 Samuel", "2 Samuel", "1 Rois", "2 Rois", "1 Chroniques", "2 Chroniques", "Esdras",
    "Néhémie", "Esther", "Job", "Psaumes", "Proverbes", "Ecclésiaste", "Cantique des cantiques",
    "Ésaïe", "Jérémie", "Lamentations", "Ézéchiel", "Daniel", "Osée", "Joël", "Amos", "Abdias",
    "Jonas", "Michée", "Nahum", "Habacuc", "Sophonie", "Aggée", "Zacharie", "Malachie",
    "Matthieu", "Marc", "Luc", "Jean", "Actes", "Romains", "1 Corinthiens", "2 Corinthiens",
    "Galates", "Éphésiens", "Philippiens", "Colossiens", "1 Thessaloniciens",
    "2 Thessaloniciens", "1 Timothée", "2 Timothée", "Tite", "Philémon", "Hébreux", "Jacques",
    "1 Pierre", "2 Pierre", "1 Jean", "2 Jean", "3 Jean", "Jude", "Apocalypse",
]

# (motif regex sur texte normalisé, {ordinal ou None: numéro du livre})
# L'ordre compte : les motifs les plus longs d'abord.
BASES: list[tuple[str, dict]] = [
    (r"cantique des cantiques|cantiques?", {None: 22}),
    (r"lamentations?(?: de jeremie)?", {None: 25}),
    (r"apocalypse(?: de (?:saint )?jean)?", {None: 66}),
    (r"actes des apotres|actes", {None: 44}),
    (r"genese", {None: 1}), (r"exode", {None: 2}), (r"levitique", {None: 3}),
    (r"nombres", {None: 4}), (r"deuteronome", {None: 5}), (r"josue", {None: 6}),
    (r"juges", {None: 7}), (r"ruth", {None: 8}),
    (r"samuel", {1: 9, 2: 10}), (r"rois", {1: 11, 2: 12}), (r"chroniques", {1: 13, 2: 14}),
    (r"esdras", {None: 15}), (r"nehemie", {None: 16}), (r"esther", {None: 17}),
    (r"job", {None: 18}), (r"psaumes?|ps", {None: 19}), (r"proverbes?", {None: 20}),
    (r"ecclesiastes?|qoheleth?", {None: 21}), (r"esaie|isaie", {None: 23}),
    (r"jeremie", {None: 24}), (r"ezechiel", {None: 26}), (r"daniel", {None: 27}),
    (r"osee", {None: 28}), (r"joel", {None: 29}), (r"amos", {None: 30}),
    (r"abdias", {None: 31}), (r"jonas", {None: 32}), (r"michee", {None: 33}),
    (r"nahum", {None: 34}), (r"habacuc", {None: 35}), (r"sophonie", {None: 36}),
    (r"aggee", {None: 37}), (r"zacharie", {None: 38}), (r"malachie", {None: 39}),
    (r"matthieu", {None: 40}), (r"marc", {None: 41}), (r"luc", {None: 42}),
    (r"jean", {None: 43, 1: 62, 2: 63, 3: 64}),
    (r"romains", {None: 45}), (r"corinthiens", {1: 46, 2: 47}), (r"galates", {None: 48}),
    (r"ephesiens", {None: 49}), (r"philippiens", {None: 50}), (r"colossiens", {None: 51}),
    (r"thessaloniciens", {1: 52, 2: 53}), (r"timothee", {1: 54, 2: 55}),
    (r"tite", {None: 56}), (r"philemon", {None: 57}), (r"hebreux", {None: 58}),
    (r"jacques", {None: 59}), (r"pierre", {1: 60, 2: 61}), (r"jude", {None: 65}),
]
_BASE_RES = [(re.compile(p), t) for p, t in BASES]

# Livres dont le nom est aussi un prénom / mot courant : on n'accepte
# « Livre N » sans verset que si le mot « chapitre » est prononcé.
AMBIGUOUS = {4, 7, 8, 15, 17, 18, 27, 29, 30, 31, 32, 41, 42, 43, 44, 56, 57, 59, 60, 61, 62, 65}

ORD_MAP = {
    "1": 1, "1er": 1, "1re": 1, "1ere": 1, "premier": 1, "premiere": 1,
    "2": 2, "2e": 2, "2eme": 2, "2nd": 2, "2nde": 2, "ii": 2, "deuxieme": 2, "second": 2, "seconde": 2,
    "3": 3, "3e": 3, "3eme": 3, "iii": 3, "troisieme": 3,
}

# ---------------------------------------------------------------------------
# Normalisation : minuscules, sans accents, nombres écrits en lettres -> chiffres
# ---------------------------------------------------------------------------
_NUM_WORDS = {
    "zero": 0, "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6,
    "sept": 7, "huit": 8, "neuf": 9, "dix": 10, "onze": 11, "douze": 12, "treize": 13,
    "quatorze": 14, "quinze": 15, "seize": 16, "vingt": 20, "vingts": 20, "trente": 30,
    "quarante": 40, "cinquante": 50, "soixante": 60, "cent": 100, "cents": 100,
}
_UN_TRIGGERS = {"chapitre", "chapitres", "verset", "versets", "psaume"}


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def _can_follow(last: int, nxt: int) -> bool:
    if last in (20, 30, 40, 50):
        return 1 <= nxt <= 9
    if last in (60, 80):
        return 1 <= nxt <= 19
    if last == 100:
        return nxt < 100
    if last == 10:
        return nxt in (7, 8, 9)
    if 2 <= last <= 9:
        return nxt == 100 or (last == 4 and nxt == 20)
    return False


def words_to_digits(text: str) -> str:
    toks = re.findall(r"[a-z0-9]+|[^a-z0-9]+", text)
    out: list[str] = []
    prev_word = ""
    i = 0
    while i < len(toks):
        w = toks[i]
        start_ok = w in _NUM_WORDS and (w not in ("un", "une") or prev_word in _UN_TRIGGERS)
        if w in ("premier", "premiere") and prev_word in _UN_TRIGGERS:
            out.append("1"); prev_word = w; i += 1
            continue
        if not start_ok:
            out.append(w)
            if re.match(r"[a-z0-9]", w):
                prev_word = w
            i += 1
            continue
        # Lecture d'un nombre composé
        cur, last, j = 0, None, i
        while True:
            v = _NUM_WORDS[toks[j]]
            if v == 100:
                cur = (cur or 1) * 100; last = 100
            elif v == 20 and last == 4:
                cur = cur - 4 + 80; last = 80
            else:
                cur += v; last = v
            end = j
            # Le mot suivant prolonge-t-il ce nombre ?
            if j + 2 < len(toks) and re.fullmatch(r"[\s-]+", toks[j + 1]):
                nxt = toks[j + 2]
                if nxt in _NUM_WORDS and _can_follow(last, _NUM_WORDS[nxt]):
                    j += 2
                    continue
                if (nxt == "et" and last in (20, 30, 40, 50, 60) and j + 4 < len(toks)
                        and re.fullmatch(r"[\s-]+", toks[j + 3]) and toks[j + 4] in ("un", "une", "onze")):
                    j += 4
                    continue
            break
        out.append(str(cur))
        prev_word = toks[end]
        i = end + 1
    return "".join(out)


def normalize(text: str) -> str:
    t = strip_accents(text).lower()
    t = t.replace("’", "'").replace("–", "-").replace("—", "-")
    t = words_to_digits(t)
    return re.sub(r"\s+", " ", t)


# ---------------------------------------------------------------------------
# Expressions régulières
# ---------------------------------------------------------------------------
_ORD = r"(?P<ord>1ere|1er|1re|2nde|2nd|2eme|2e|3eme|3e|iii|ii|1|2|3|premiere|premier|deuxieme|secondes?|second|troisieme)"
_CONN = r"(?:(?:livre|epitre|lettre)s?\s+(?:de\s+|des\s+|du\s+|aux\s+|a\s+)?(?:saint\s+)?)?"
_BASE_ALT = "|".join(f"(?:{p})" for p, _ in BASES)
_BOOK = rf"(?<![a-z0-9'])(?:{_ORD}\s*{_CONN})?(?P<base>{_BASE_ALT})(?![a-z])"
_LEAD = (r"(?:(?:l'|le\s+|la\s+)?(?:livre|evangile|epitre|lettre)\s+(?:de\s+|du\s+|des\s+|d'|selon\s+|aux\s+|a\s+)"
         r"(?:saint\s+|la\s+|l')?|la\s+|l')?")
_RANGE = (rf"(?:\s*(?:-|a|au|jusqu'au|et)\s*(?:(?:au\s+)?versets?\s+)?(?P<v2>\d{{1,3}})(?!\d)"
          rf"(?!\s*(?:{_BASE_ALT})\b))?")
_VERSE = (r"(?:(?:\s*[:.]\s*|\s*,\s*(?:(?:au\s+|aux\s+)?(?:versets?|v\.?)\s*)?"
          r"|\s+(?:au\s+|aux\s+)?(?:versets?|v\.?)\s*|\s+(?=\d))(?P<v1>\d{1,3})(?!\d)" + _RANGE + ")?")

FWD = re.compile(
    _BOOK + r"(?:\s*,)?\s*(?:au\s+|,\s*)?(?P<kw>chapitres?\s+|chap\.?\s*)?(?P<ch>\d{1,3})(?!\d)" + _VERSE
)
REV1 = re.compile(
    r"chapitre\s+(?P<ch>\d{1,3})\s+(?:de\s+|du\s+|des\s+|d')" + _LEAD + _BOOK
    + r"(?:\s*,?\s*(?:au\s+)?(?:versets?|v\.?)\s*(?P<v1>\d{1,3})" + _RANGE + ")?"
)
REV2 = re.compile(
    r"versets?\s+(?P<v1>\d{1,3})" + _RANGE + r"\s+(?:du|au)\s+chapitre\s+(?P<ch>\d{1,3})\s+(?:de\s+|du\s+|des\s+|d')"
    + _LEAD + _BOOK
)


@dataclass(frozen=True)
class Reference:
    book: int            # 1..66
    chapter: int
    v1: int | None = None
    v2: int | None = None

    @property
    def book_name(self) -> str:
        return BOOK_NAMES[self.book - 1]

    def __str__(self) -> str:
        s = f"{self.book_name} {self.chapter}"
        if self.v1:
            s += f":{self.v1}"
            if self.v2 and self.v2 > self.v1:
                s += f"-{self.v2}"
        return s


def _resolve_book(ord_s: str | None, base_s: str) -> int | None:
    for rx, table in _BASE_RES:
        if rx.fullmatch(base_s):
            n = ORD_MAP.get(ord_s) if ord_s else None
            if n in table:
                return table[n]
            if None in table:
                return table[None]
            return table[min(k for k in table if k is not None)]
    return None


def find_references(text: str, bible=None) -> list[Reference]:
    """Retourne les références trouvées dans `text` (dans l'ordre d'apparition).
    Si `bible` est fourni, les références inexistantes (chapitre/verset hors limites) sont écartées."""
    norm = normalize(text)
    taken: list[tuple[int, int]] = []
    found: list[tuple[int, Reference]] = []
    for rx, has_kw in ((REV2, True), (REV1, True), (FWD, False)):
        for m in rx.finditer(norm):
            s, e = m.span()
            if any(s < te and ts < e for ts, te in taken):
                continue
            book = _resolve_book(m.group("ord"), m.group("base"))
            if book is None:
                continue
            ch = int(m.group("ch"))
            v1 = int(m.group("v1")) if m.group("v1") else None
            v2 = int(m.group("v2")) if m.groupdict().get("v2") else None
            kw = has_kw or bool(m.groupdict().get("kw"))
            if v1 is None and not kw and book in AMBIGUOUS:
                continue  # « Marc 12 » : trop ambigu sans « chapitre » ni verset
            if ch == 0 or v1 == 0:
                continue
            if v2 is not None and (v1 is None or v2 <= v1):
                v2 = None
            ref = Reference(book, ch, v1, v2)
            if bible is not None and not bible.exists(ref):
                continue
            taken.append((s, e))
            found.append((s, ref))
    found.sort(key=lambda x: x[0])
    return [r for _, r in found]
