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
