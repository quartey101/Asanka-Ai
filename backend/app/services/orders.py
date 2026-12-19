import sys
from collections import defaultdict
from pathlib import Path

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models.order import Call, Item, Line, Modifier, Order
from app.schemas.order import Dish, Menu, Option, Pick


def seed(db: Session, menu: Menu) -> None:
    db.execute(update(Item).values(available=False))
    db.execute(delete(Modifier))
    for dish in menu.items:
        db.merge(Item(**dish.model_dump(exclude={"options"})))
    db.flush()
    for dish in menu.items:
        db.add_all(Modifier(item_id=dish.id, **o.model_dump()) for o in dish.options)
    db.flush()


def catalog(db: Session) -> dict[str, Dish]:
    items = db.scalars(select(Item).order_by(Item.id).with_for_update(read=True)).all()
    opts = defaultdict(list)
    for o in db.scalars(select(Modifier).order_by(Modifier.id)):
        opts[o.item_id].append(Option.model_validate(o, from_attributes=True))
    # Retain unavailable names for disambiguation. Removed SKUs may have
    # historical order references but no longer have modifier rows.
    return {
        i.id: Dish(
            id=i.id,
            name=i.name,
            aliases=i.aliases,
            cents=i.cents,
            tax_bps=i.tax_bps,
            available=i.available,
            required=i.required if i.available else [],
            options=opts[i.id],
        )
        for i in items
    }


def options(d: Dish, p: Pick) -> list[Option]:
    selected = [o for o in d.options if o.id in p.modifiers and o.available]
    if not d.available or len({o.category for o in selected}) != len(p.modifiers):
        raise ValueError("invalid choice")
    return selected


def missing(d: Dish, p: Pick) -> list[str]:
    return [c for c in d.required if c not in {o.category for o in options(d, p)}]


def quote(menu: dict[str, Dish], cart: list[Pick]) -> dict:
    if not cart or sum(p.quantity for p in cart) > 40:
        raise ValueError("invalid cart size")
    lines = []
    subtotal = tax = 0
    for p in cart:
        d = menu.get(p.item_id)
        if not d or missing(d, p):
            raise ValueError("unavailable or incomplete")
        opts = options(d, p)
        unit = d.cents + sum(o.cents for o in opts)
        amount = unit * p.quantity
        subtotal += amount
        tax += (amount * d.tax_bps + 5000) // 10000
        lines.append(
            dict(
                name=d.name,
                item_id=d.id,
                quantity=p.quantity,
                unit=unit,
                options=[o.model_dump() for o in opts],
            )
        )
    return dict(lines=lines, subtotal=subtotal, tax=tax, total=subtotal + tax)


def confirm(db: Session, call: Call, cart: list[Pick], review: dict) -> Order:
    current = quote(catalog(db), cart)
    if call.state != "confirmation" or current != review:
        raise ValueError("review required")
    lines = current.pop("lines")
    order = Order(sid=call.sid, destination=get_settings().clover_mode, **current)
    db.add(order)
    db.flush()
    db.add_all(Line(order_id=order.id, **line) for line in lines)
    return order


if __name__ == "__main__":
    menu = Menu.model_validate_json(Path(sys.argv[1]).read_text())
    with SessionLocal.begin() as db:
        seed(db, menu)
