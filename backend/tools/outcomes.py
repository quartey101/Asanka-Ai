"""Score independently audited full calls and merchant exports, without caller data."""

import json
import sys
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from app.schemas.order import Model, Pick
from app.services.translate import LANGS
from tools.evaluate import slots


class Outcome(Model):
    id: str = Field(min_length=1)
    origin: Literal["real", "synthetic"]
    language: Literal["en", "twi", "gaa", "ewe", "fr", "es"]
    expected: list[Pick]
    actual: list[Pick]
    should_confirm: bool
    confirmed: bool
    had_failure: bool
    receipts: int = Field(ge=0)
    kitchen_ms: int | None = Field(ge=0)

    @model_validator(mode="after")
    def audit(self) -> Outcome:
        if (not self.confirmed and (self.receipts or self.had_failure)) or (
            self.kitchen_ms is not None and not self.receipts
        ):
            raise ValueError("inconsistent submission record")
        return self


def score(rows: list[Outcome]) -> dict:
    if (
        not rows
        or len(set(r.id for r in rows)) != len(rows)
        or len(set(r.origin for r in rows)) != 1
    ):
        raise ValueError("expected unique, single-origin calls")
    report = {}
    for lang in (*LANGS, "overall"):
        calls = [r for r in rows if lang == "overall" or r.language == lang]
        correct = sum(
            r.confirmed == r.should_confirm
            and slots(r.actual, "all") == slots(r.expected, "all")
            for r in calls
        )
        confirmed = [r for r in calls if r.confirmed]
        failed = [r for r in confirmed if r.had_failure]
        observed = [r.kitchen_ms for r in confirmed if r.kitchen_ms is not None]
        report[lang] = dict(
            calls=len(calls),
            correct=correct,
            exact=correct / len(calls) if calls else None,
            incorrect=(len(calls) - correct) / len(calls) if calls else None,
            confirmed=len(confirmed),
            failure_count=len(failed),
            success=sum(r.receipts > 0 for r in confirmed) / len(confirmed)
            if confirmed
            else None,
            duplicates=sum(r.receipts > 1 for r in confirmed) / len(confirmed)
            if confirmed
            else None,
            recovery=sum(r.receipts > 0 for r in failed) / len(failed)
            if failed
            else None,
            observed=len(observed),
            kitchen_mean_ms=sum(observed) / len(observed) if observed else None,
        )
    return {"origin": rows[0].origin, "results": report}


if __name__ == "__main__":
    print(
        json.dumps(
            score(
                [
                    Outcome.model_validate_json(line)
                    for line in Path(sys.argv[1]).read_text().splitlines()
                ]
            ),
            indent=2,
        )
    )
