import pytest

from app.core.database import SessionLocal
from app.models.order import Call
from app.schemas.order import Pick
from app.services.orders import catalog, confirm, quote


def test_order(seeded):
    cart = [
        Pick(item_id="J", quantity=2, modifiers=["CH"]),
        Pick(item_id="C", quantity=1),
    ]
    with SessionLocal.begin() as db:
        call = Call(sid="cart", state="confirmation")
        db.add(call)
        db.flush()
        q = quote(catalog(db), cart)
        assert q["total"] == 3150
        with pytest.raises(ValueError):
            confirm(db, call, cart, {})
        assert confirm(db, call, cart, q).payment == "unpaid"


@pytest.mark.parametrize(
    "item,mods",
    [("J", []), ("J", ["CH", "FI"]), ("C", ["CH"]), ("T", []), ("unknown", [])],
)
def test_invalid(menu, item, mods):
    with pytest.raises(ValueError):
        quote(menu.index(), [Pick(item_id=item, quantity=1, modifiers=mods)])
