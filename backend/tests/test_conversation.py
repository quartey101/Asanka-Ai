from concurrent.futures import ThreadPoolExecutor

import pytest

from app.core.database import SessionLocal
from app.models.order import Call, Item, Order
from app.services.conversation import advance


def test_concurrent_calls(seeded):
    with SessionLocal.begin() as db:
        db.add_all(Call(sid=str(i), state="taking") for i in range(8))

    def order(i):
        sid = str(i)
        advance(sid, "1", f"{i + 1} coke")
        advance(sid, "2", "done")
        advance(sid, "3", "yes")
        with pytest.raises(ValueError):
            advance(sid, "3", "yes")

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(order, range(8)))
    with SessionLocal() as db:
        assert {o.sid: o.total for o in db.query(Order)} == {
            str(i): 210 * (i + 1) for i in range(8)
        }


def test_stale_menu(seeded):
    with SessionLocal.begin() as db:
        db.add(Call(sid="a", state="taking"))
    advance("a", "1", "coke")
    advance("a", "2", "done")
    with SessionLocal.begin() as db:
        db.get(Item, "C").cents += 50
    assert advance("a", "3", "yes").state == "handoff"


def test_demo(seeded, capsys):
    from app.demo import demo

    demo()
    output = capsys.readouterr().out
    assert "Simulated receipt mock-" in output and "unpaid" in output


def test_unavailable_item_blocks_fuzzy_substitution(seeded):
    with SessionLocal.begin() as db:
        db.add(Call(sid="sold-out", state="taking"))
        db.add(
            Item(
                id="similar",
                name="Grilled Tilapias",
                cents=1500,
                tax_bps=0,
                aliases=[],
                available=True,
                required=[],
            )
        )
    r = advance("sold-out", "1", "grilled tilapia")
    assert r.intent == "clarify" and not r.data["cart"]
    assert advance("sold-out", "2", "grilled tilapias").intent == "add"


def test_removed_required_item_isnt_offered_after_reseed(seeded, menu):
    from app.services.orders import seed

    menu.items = [item for item in menu.items if item.id != "J"]
    with SessionLocal.begin() as db:
        seed(db, menu)
        db.add(Call(sid="refresh", state="taking"))
    prompt = advance("refresh", "1", "menu").prompt
    assert "Jollof" not in prompt and "Tilapia" not in prompt and "Coke" in prompt
