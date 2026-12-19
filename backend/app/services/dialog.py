"""Pure transition function. Reject a whole utterance on any invalid clause."""

import re
from dataclasses import dataclass

from app.schemas.order import Pick
from app.services.matching import Catalog, count, customize, match, norm, parse
from app.services.orders import missing, quote

TERMINAL = {"completion", "cancelled", "handoff", "disconnected"}


@dataclass
class Turn:
    state: str
    data: dict
    intent: str
    prompt: str


def summary(q: dict) -> str:
    parts = []
    for line in q["lines"]:
        choices = "".join(" with " + o["name"] for o in line["options"])
        parts.append(f"{line['quantity']} {line['name']}{choices}")
    return (
        ", ".join(parts) + f". Total {q['total'] / 100:.2f} dollars. Is that correct?"
    )


def picks(data: dict) -> list[Pick]:
    return [Pick.model_validate(p) for p in data.get("cart", [])]


def locate(cart: list[Pick], item: str) -> int:
    indices = [i for i, p in enumerate(cart) if p.item_id == item]
    if len(indices) != 1:
        raise ValueError("specify line")
    return indices[0]


def pending(cart: list[Pick], menu: Catalog) -> tuple[int, str] | None:
    for i, p in enumerate(cart):
        groups = missing(menu[p.item_id], p)
        if groups:
            return i, groups[0]
    return None


def split_items(text: str, menu: Catalog, fuzzy: bool) -> list[str]:
    """Resolve 'and' as another option only for an unambiguous modifier."""
    clauses = []
    for group in re.split(r" (?:and add|add|na add) ", text.removeprefix("add ")):
        parts = group.split(" and ")
        clause = parts[0]
        for part in parts[1:]:
            if " with " in clause:
                dish = menu[parse(clause, menu, fuzzy).item_id]
                if any(norm(o.name) == part for o in dish.options):
                    if any(
                        part == norm(n)
                        for d in menu.values()
                        for n in (d.name, *d.aliases)
                    ):
                        raise ValueError("ambiguous option")
                    clause += " with " + part
                    continue
            clauses.append(clause)
            clause = part
        clauses.append(clause)
    return clauses


def edit(text: str, cart: list[Pick], menu: Catalog, fuzzy: bool) -> str:
    if text.startswith(("remove ", "delete ", "change ", "replace ", "modify ")):
        verb, body = text.split(" ", 1)
        before, _, after = (
            re.split(r"( to | with )", body, maxsplit=1)
            if re.search(r" to | with ", body)
            else (body, "", "")
        )
        amount, name = count(before)
        d = match(name, menu, fuzzy)
        idx = locate(cart, d.id)
        p = cart[idx]
        if verb in ("remove", "delete", "replace") or (
            verb == "change"
            and after
            and count(after)[1]
            and norm(after) not in [norm(o.name) for o in d.options]
        ):
            n = amount or p.quantity
            if n > p.quantity:
                raise ValueError("too many")
            if n == p.quantity:
                cart.pop(idx)
            else:
                cart[idx] = Pick(
                    item_id=d.id, quantity=p.quantity - n, modifiers=p.modifiers
                )
            if verb in ("remove", "delete"):
                if after:
                    raise ValueError("unclear")
                return "remove"
            other = parse(after, menu, fuzzy)
            if count(after)[0] is None:
                other = Pick(
                    item_id=other.item_id, quantity=n, modifiers=other.modifiers
                )
            cart.append(other)
            return "replace"
        qty, rest = count(after)
        if qty and not rest and not amount:
            cart[idx] = Pick(item_id=d.id, quantity=qty, modifiers=p.modifiers)
            return "change"
        if amount:
            raise ValueError("unclear")
        cart[idx] = customize(d, p, after)
        return "modify"
    need = pending(cart, menu)
    if need and not text.startswith("add "):
        idx, _ = need
        p = cart[idx]
        opts, _, extra = text.partition(" add ")
        opts = re.sub(r" (for both|for all)$", "", opts)
        cart[idx] = customize(menu[p.item_id], p, opts)
        if not extra:
            return "modify"
        text = extra
    split = re.fullmatch(
        r"two (?:plates of )?(.+?) one with (.+?) and the other with (.+?)(?: add (.+))?",
        text,
    )
    if split:
        name, a, b, extra = split.groups()
        clauses = [name + " with " + a, name + " with " + b] + (
            [extra] if extra else []
        )
    else:
        clauses = split_items(text, menu, fuzzy)
    for clause in clauses:
        cart.append(parse(clause, menu, fuzzy))
    return "add"


def combine_identical(cart: list[Pick]) -> list[Pick]:
    # Never combine variants with different preparation instructions.
    lines: dict[tuple[str, tuple[str, ...]], Pick] = {}
    for p in cart:
        key = (p.item_id, tuple(sorted(p.modifiers)))
        if key in lines:
            p = Pick(
                item_id=p.item_id,
                modifiers=p.modifiers,
                quantity=lines[key].quantity + p.quantity,
            )
        lines[key] = p
    return list(lines.values())


def step(state: str, data: dict, raw: str, menu: Catalog, fuzzy: bool = True) -> Turn:
    if state in TERMINAL:
        raise ValueError("closed call")
    text = norm(raw)
    if re.search(
        r"\b(staff|person|human|employee|agent|allerg\w*|ingredients?|gluten|nuts?|operator|humain|persona)\b",
        text,
    ):
        return Turn("handoff", data, "handoff", "Please hold for staff.")
    if text in ("cancel", "cancel order", "cancel my order", "annuler", "cancelar"):
        return Turn("cancelled", {}, "cancel", "Order cancelled.")
    if state == "confirmation" and text in (
        "yes",
        "confirm",
        "yes please",
        "correct",
        "oui",
        "sí",
        "si",
    ):
        return Turn(
            "completion",
            data,
            "confirm",
            "Order recorded. Staff must still verify kitchen delivery. Pay at the cashier.",
        )
    cart = picks(data)
    clean = {"cart": data.get("cart", [])}
    if text in ("no", "non", "wrong", "change my order"):
        return Turn("correction", clean, "correct", "What should I change?")
    try:
        if (
            not text
            or len(text) > 350
            or re.search(r"\b(?:not|without|except|no|or)\b", text)
            or re.search(r"-\d|\d[.,]\d", raw)
        ):
            raise ValueError("unclear")
        if text in (
            "done",
            "that s all",
            "thats all",
            "review",
            "check out",
            "finish",
            "listo",
            "terminé",
        ):
            q = quote(menu, cart)
            return Turn("confirmation", clean | {"quote": q}, "review", summary(q))
        for prefix, intent in (
            ("how much is ", "price"),
            ("price of ", "price"),
            ("do you have ", "availability"),
        ):
            if text.startswith(prefix):
                d = match(text.removeprefix(prefix), menu, fuzzy)
                return Turn(
                    "taking",
                    clean,
                    intent,
                    f"{d.name} is available from {d.cents / 100:.2f} dollars. What would you like?",
                )
        if text in ("menu", "what do you have"):
            available = [d.name for d in menu.values() if d.available]
            if not available:
                return Turn("handoff", data, "handoff", "Please hold for staff.")
            return Turn(
                "taking",
                clean,
                "availability",
                ", ".join(available[:6]) + ". What would you like?",
            )
        text = re.sub(
            r"^(?:actually |please |i want |i would like |can i get |me pɛ |je voudrais |quiero )+",
            "",
            text,
        )
        intent = edit(text, cart, menu, fuzzy)
        if sum(p.quantity for p in cart) > 40:
            raise ValueError("large order")
        cart = combine_identical(cart)
        clean = {"cart": [p.model_dump() for p in cart]}
        need = pending(cart, menu)
        if need:
            i, group = need
            dish = menu[cart[i].item_id]
            names = [
                o.name for o in dish.options if o.available and o.category == group
            ]
            return Turn(
                "modifiers",
                clean,
                intent,
                f"For {dish.name}, choose " + " or ".join(names) + ".",
            )
        return Turn("taking", clean, intent, "Anything else? Say done for review.")
    except KeyError, ValueError:
        tries = data.get("tries", 0) + 1
        if tries >= 3:
            return Turn("handoff", data, "handoff", "Please hold for staff.")
        return Turn(
            "correction",
            {"cart": data.get("cart", []), "tries": tries},
            "clarify",
            "Please repeat one menu item or change at a time, or say staff.",
        )
