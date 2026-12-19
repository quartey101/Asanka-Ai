import json
from datetime import timedelta
from unittest.mock import Mock

import httpx

from app.core.config import Settings
from app.core.database import SessionLocal
from app.models.order import Call, Line, Order, now
from app.services.clover import MockPOS, Sandbox
from app.services.conversation import advance
from app.worker import dispatch, inspect, reconcile


def confirmed():
    with SessionLocal.begin() as db:
        db.add(Call(sid="pos", state="taking"))
    for text in ("two jollof with fish", "done", "yes"):
        advance("pos", text, text)
    with SessionLocal() as db:
        return db.query(Order).one().id


def test_dispatch(seeded):
    key = confirmed()
    pos = MockPOS()
    assert dispatch(pos) and not dispatch(pos)
    inspect(pos, key)
    with SessionLocal() as db:
        order = db.get(Order, key)
        assert order.remote_state == "simulated" and order.payment == "unpaid"


def test_timeout_never_reposts(seeded):
    key = confirmed()
    pos = MockPOS()
    pos.create = Mock(side_effect=httpx.ReadTimeout("lost"))
    assert dispatch(pos) and not dispatch(pos)
    assert pos.create.call_count == 1
    with SessionLocal() as db:
        assert db.get(Order, key).status == "review"
    inspect(pos, key, "mock-" + key)


def test_retry_and_stale(seeded):
    key = confirmed()
    pos = MockPOS()
    pos.create = Mock(side_effect=httpx.ConnectTimeout("before"))
    assert dispatch(pos) and not dispatch(pos)
    with SessionLocal.begin() as db:
        o = db.get(Order, key)
        assert o.due > now() and o.status == "queued"
        o.status = "sending"
        o.due = now() - timedelta(seconds=1)
    reconcile(pos)
    with SessionLocal() as db:
        assert db.get(Order, key).status == "review"


def test_sandbox_contract(menu):
    def transport(req):
        assert req.headers["Idempotency-Key"]
        if req.url.path.endswith("/items"):
            return httpx.Response(
                200,
                json={
                    "elements": [dict(id="C", name="Coke", price=250, available=True)]
                },
            )
        if req.url.path.endswith("/modifier_groups"):
            return httpx.Response(200, json={"elements": []})
        assert req.url.path.endswith("/atomic_order/orders")
        body = json.loads(req.content)
        assert len(body["orderCart"]["lineItems"]) == 2 and "payment" not in str(body)
        return httpx.Response(200, json={"id": "test"})

    pos = Sandbox(
        Settings(
            clover_mode="sandbox",
            clover_merchant_id="fixture",
            clover_order_type="toGo",
            clover_api_key="fixture",
        ),
        httpx.MockTransport(transport),
    )
    assert pos.sync(menu).index()["C"].cents == 250
    assert pos.create("one", [Line(item_id="C", quantity=2, options=[])]) == "test"


def test_retry_succeeds(seeded):
    key = confirmed()
    pos = MockPOS()
    pos.create = Mock(side_effect=[httpx.ConnectTimeout("before"), "mock-" + key])
    assert dispatch(pos)
    with SessionLocal.begin() as db:
        db.get(Order, key).due = now() - timedelta(seconds=1)
    assert dispatch(pos)
    assert [call.args[0] for call in pos.create.call_args_list] == [key, key]
    with SessionLocal() as db:
        assert db.get(Order, key).status == "accepted"


def test_wrong_destination(seeded):
    confirmed()
    pos = MockPOS()
    pos.mode = "sandbox"
    assert not dispatch(pos)


def test_duplicate_receipt_goes_to_review_without_resubmission(seeded):
    first = confirmed()
    pos = MockPOS()
    pos.create = Mock(return_value="same-receipt")
    assert dispatch(pos)
    with SessionLocal.begin() as db:
        db.add(Call(sid="second", state="taking"))
    for text in ("sprite", "done", "yes"):
        advance("second", text, text)
    assert dispatch(pos) and not dispatch(pos)
    with SessionLocal() as db:
        assert db.get(Order, first).status == "accepted"
        other = db.query(Order).filter_by(sid="second").one()
        assert other.status == "review" and other.pos_id is None
    assert pos.create.call_count == 2
