from pathlib import Path

import pytest

from tools.evaluate import Example, evaluate


def test_synthetic(menu):
    rows = [
        Example.model_validate_json(s)
        for s in Path("examples/synthetic.jsonl").read_text().splitlines()
    ]
    result = evaluate(rows, menu, "synthetic", True)
    assert result["overall"]["n"] == len(rows)
    assert result["ewe"]["intent"]["rate"] is None
    with pytest.raises(ValueError):
        evaluate(rows + rows, menu, "synthetic", True)
    with pytest.raises(ValueError):
        evaluate(rows, menu, "real", True)


def test_outcomes():
    from tools.outcomes import Outcome, score

    row = Outcome.model_validate_json(
        '{"id":"a","language":"en","origin":"synthetic","expected":[{"item_id":"C","quantity":1}],"actual":[{"item_id":"C","quantity":2}],"should_confirm":true,"confirmed":true,"receipts":2,"had_failure":true,"kitchen_ms":10}'
    )
    result = score([row])["results"]["overall"]
    assert (
        result["incorrect"] == 1
        and result["duplicates"] == 1
        and result["kitchen_mean_ms"] == 10
    )
    assert score([row])["results"]["gaa"]["success"] is None
