import argparse
import json
import logging
from datetime import timedelta
from pathlib import Path
from time import sleep

import httpx
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models.order import Line, Order, now
from app.schemas.order import Menu
from app.services.clover import POS, Sandbox, adapter
from app.services.orders import seed


def alert(key: str, status: str) -> None:
    logging.error(
        json.dumps({"event": "pos_attention", "order": key, "status": status})
    )


def dispatch(pos: POS) -> bool:
    with SessionLocal.begin() as db:
        order = db.scalar(
            select(Order)
            .where(
                Order.status == "queued",
                Order.destination == pos.mode,
                Order.due <= now(),
            )
            .order_by(Order.due)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if not order:
            return False
        key = order.id
        order.status = "sending"
        order.attempts += 1
        order.due = now() + timedelta(minutes=2)
        lines = list(
            db.scalars(select(Line).where(Line.order_id == key).order_by(Line.id))
        )
        for line in lines:
            db.expunge(line)
    receipt = None
    try:
        receipt = pos.create(key, lines)
        status = "accepted" if receipt else "review"
    except httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout:
        status = "queued"
    except httpx.HTTPStatusError as exc:
        status = (
            "failed"
            if exc.response.status_code in (400, 401, 403, 404, 422)
            else "review"
        )
    except Exception:
        status = "review"
    with SessionLocal.begin() as db:
        order = db.get_one(Order, key, with_for_update=True)
        if order.status != "sending":
            alert(key, "late_result")
            return True
        if status == "queued":
            if order.attempts >= 4:
                status = "failed"
            else:
                order.due = now() + timedelta(seconds=2**order.attempts)
        if status == "accepted":
            try:
                # Two workers can receive the same remote ID. Let the unique
                # constraint arbitrate, then quarantine the conflicting order.
                with db.begin_nested():
                    order.pos_id = receipt
                    db.flush()
            except IntegrityError as exc:
                if getattr(exc.orig, "pgcode", None) != "23505":
                    raise
                status = "review"
        order.status = status
        if status in ("review", "failed"):
            alert(key, status)
    return True


def reconcile(pos: POS) -> None:
    with SessionLocal.begin() as db:
        expired = db.scalars(
            update(Order)
            .where(
                Order.destination == pos.mode,
                Order.status == "sending",
                Order.due < now(),
            )
            .values(status="review")
            .returning(Order.id)
        )
        for key in expired:
            alert(key, "review")


def inspect(pos: POS, key: str, receipt: str | None = None) -> None:
    with SessionLocal() as db:
        order = db.get_one(Order, key)
        if order.destination != pos.mode or (receipt and order.status != "review"):
            raise ValueError("wrong environment or status")
        ref = receipt or order.pos_id
        if not ref:
            raise ValueError("check merchant records first")
    result = pos.lookup(key, ref)
    if result.get("id") != ref:
        raise ValueError("receipt mismatch")
    with SessionLocal.begin() as db:
        order = db.get_one(Order, key, with_for_update=True)
        if receipt and order.status == "review":
            order.pos_id = ref
            order.status = "accepted"
        order.remote_state = result.get("state")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action", choices=["run", "once", "sync", "reconcile", "inspect"]
    )
    parser.add_argument("--menu", type=Path)
    parser.add_argument("--order")
    parser.add_argument("--staff-verified-receipt")
    args = parser.parse_args()
    pos = adapter(get_settings())
    if args.action == "sync":
        if not isinstance(pos, Sandbox) or not args.menu:
            parser.error("requires sandbox and curated --menu")
        menu = pos.sync(Menu.model_validate_json(args.menu.read_text()))
        with SessionLocal.begin() as db:
            seed(db, menu)
    elif args.action == "inspect":
        inspect(pos, args.order, args.staff_verified_receipt)
    elif args.action == "reconcile":
        reconcile(pos)
    else:
        while True:
            reconcile(pos)
            worked = dispatch(pos)
            if args.action == "once":
                return
            if not worked:
                sleep(2)


if __name__ == "__main__":
    main()
