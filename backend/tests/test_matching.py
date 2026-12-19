import pytest

from app.services.matching import match, parse


def test_rank(menu):
    m = menu.index()
    assert parse("two jellof rice with fish", m).quantity == 2
    assert match("fried rise", m).id == "F"
    assert match("coca cola", m).id == "C"
    m["C"].aliases.append("drink")
    m["S"].aliases.append("drink")
    for bad in [
        "drink",
        "rice",
        "grilled tilapia",
        "lobster",
        "coke without ice",
        "zero coke",
    ]:
        with pytest.raises(ValueError):
            match(bad, m)
    with pytest.raises(ValueError):
        match("fried rise", m, False)
