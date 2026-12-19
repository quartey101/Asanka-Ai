"""Evaluate frozen turns with gold prior state, never feeding labels into prediction."""

import argparse
import hashlib
import json
from pathlib import Path
from typing import Literal

from pydantic import Field

from app.core.config import get_settings
from app.schemas.order import Menu, Model, Pick
from app.services.dialog import picks, step
from app.services.speech import providers
from app.services.translate import LANGS, protected


class Example(Model):
    id: str = Field(min_length=1)
    origin: Literal["synthetic", "real"]
    language: Literal["en", "twi", "gaa", "ewe", "fr", "es"]
    text: str
    state: Literal["taking", "modifiers", "confirmation", "correction"] = "taking"
    prior: list[Pick] = []
    intent: Literal[
        "add",
        "remove",
        "change",
        "modify",
        "replace",
        "price",
        "availability",
        "review",
        "confirm",
        "correct",
        "cancel",
        "handoff",
        "clarify",
    ]
    expected: list[Pick]
    final: Literal["completion", "cancelled", "handoff"] | None = None


def slots(cart: list[Pick], which: str) -> list:
    return sorted(
        (
            p.item_id,
            p.quantity if which in ("quantity", "all") else 0,
            tuple(sorted(p.modifiers)) if which in ("modifiers", "all") else (),
        )
        for p in cart
    )


def evaluate(rows: list[Example], menu: Menu, origin: str, fuzzy: bool) -> dict:
    if len({r.id for r in rows}) != len(rows) or any(r.origin != origin for r in rows):
        raise ValueError("mixed origins or duplicate IDs")
    if origin == "real" and get_settings().speech_mode != "live":
        raise ValueError("real evaluation requires live translation")
    results = {k: [] for k in (*LANGS, "overall")}
    names = [
        s
        for d in menu.items
        for s in (d.name, *d.aliases, *(o.name for o in d.options))
    ]
    for row in rows:
        score = dict(
            intent=False,
            items=False,
            quantity=False,
            modifiers=False,
            clarifications=False,
            errors=False,
        )
        if row.final:
            score["complete"] = False
        try:
            text = protected(
                providers(row.language).translator, row.text, row.language, "en", names
            )
            turn = step(
                row.state,
                {"cart": [p.model_dump() for p in row.prior]},
                text,
                menu.index(),
                fuzzy,
            )
            score["intent"] = turn.intent == row.intent
            score["clarifications"] = turn.intent == "clarify"
            for k in ("items", "quantity", "modifiers"):
                score[k] = slots(picks(turn.data), k) == slots(row.expected, k)
            if row.final:
                score["complete"] = turn.state == row.final and slots(
                    picks(turn.data), "all"
                ) == slots(row.expected, "all")
        except Exception:
            score["errors"] = True
        for k in (row.language, "overall"):
            results[k].append(score)
    report = {}
    for k, entries in results.items():
        n = len(entries)
        report[k] = {"n": n}
        for metric in (
            "intent",
            "items",
            "quantity",
            "modifiers",
            "clarifications",
            "errors",
            "complete",
        ):
            values = [s[metric] for s in entries if metric in s]
            report[k][metric] = {
                "hits": sum(values),
                "n": len(values),
                "rate": sum(values) / len(values) if values else None,
            }
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    parser.add_argument("--menu", type=Path, default=Path("menu.example.json"))
    parser.add_argument("--origin", choices=["synthetic", "real"], required=True)
    parser.add_argument("--append", action="store_true")
    parser.add_argument("--exact", action="store_true")
    args = parser.parse_args()
    if args.origin == "real" and "private" not in args.file.parts:
        parser.error("keep real data under private/")
    rows = (
        [
            Example.model_validate_json(line)
            for line in args.file.read_text().splitlines()
        ]
        if args.file.exists()
        else []
    )
    if args.append:
        row = Example.model_validate_json(input("Labeled JSON > "))
        if row.origin != args.origin or any(
            r.id == row.id or r.origin != row.origin for r in rows
        ):
            parser.error("origin or ID conflict")
        args.file.parent.mkdir(parents=True, exist_ok=True)
        with args.file.open("a") as f:
            print(row.model_dump_json(), file=f)
        return
    if not rows:
        parser.error("empty dataset")
    report = evaluate(
        rows,
        Menu.model_validate_json(args.menu.read_text()),
        args.origin,
        not args.exact,
    )
    print(
        json.dumps(
            {
                "origin": args.origin,
                "mode": get_settings().speech_mode,
                "exact": args.exact,
                "sha256": hashlib.sha256(args.file.read_bytes()).hexdigest(),
                "results": report,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
