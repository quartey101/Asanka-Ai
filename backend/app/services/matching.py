import re
import unicodedata

from rapidfuzz.fuzz import ratio

from app.schemas.order import Dish, Pick
from app.services.orders import options

type Catalog = dict[str, Dish]
numbers = dict(
    zip(
        "a an one two three four five six seven eight nine ten un une deux trois uno una dos tres".split(),
        [1, 1, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 1, 1, 2, 3, 1, 1, 2, 3],
        strict=True,
    )
)


def norm(text: str) -> str:
    return " ".join(
        re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold())
    )


def count(text: str) -> tuple[int | None, str]:
    first, _, rest = text.partition(" ")
    n = int(first) if first.isdecimal() else numbers.get(first)
    if n is None:
        return None, text
    if not 1 <= n <= 20:
        raise ValueError("quantity")
    return n, re.sub(r"^plates? of ", "", rest)


def match(text: str, menu: Catalog, fuzzy: bool = True) -> Dish:
    if (
        not text
        or not menu
        or re.search(r"\b(no|without|not|except|and|or|\d+)\b", text)
    ):
        raise ValueError("unclear")
    scores = {
        i: max(ratio(text, norm(s)) for s in [d.name, *d.aliases])
        for i, d in menu.items()
    }
    ranked = sorted(scores, key=scores.get, reverse=True)
    if not ranked or not menu[ranked[0]].available:
        raise ValueError("unavailable")
    top = scores[ranked[0]]
    if top < 100 and (not fuzzy or top < 84 or len(text) < 5):
        raise ValueError("unclear")
    if len(ranked) > 1 and (
        top == scores[ranked[1]] or (top < 100 and top - scores[ranked[1]] < 8)
    ):
        raise ValueError("ambiguous")
    return menu[ranked[0]]


def customize(d: Dish, p: Pick, text: str) -> Pick:
    selected = {o.category: o.id for o in options(d, p)}
    changed = set()
    for part in re.split(r" and | with ", text):
        choices = [o for o in d.options if o.available and norm(o.name) == part]
        if len(choices) != 1 or choices[0].category in changed:
            raise ValueError("invalid modifier")
        o = choices[0]
        selected[o.category] = o.id
        changed.add(o.category)
    return Pick(item_id=d.id, quantity=p.quantity, modifiers=list(selected.values()))


def parse(text: str, menu: Catalog, fuzzy: bool = True) -> Pick:
    qty, body = count(text)
    name, _, mods = body.partition(" with ")
    d = match(name, menu, fuzzy)
    p = Pick(item_id=d.id, quantity=qty or 1)
    return customize(d, p, mods) if mods else p
