import secrets
import xml.etree.ElementTree as ET

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from twilio.request_validator import RequestValidator

from app.core.database import SessionLocal
from app.main import app, settings
from app.models.order import Call, Event
from app.services.audio import Segmenter, pcm8, wav


@pytest.fixture
def phone(monkeypatch, seeded):
    token = secrets.token_hex()
    monkeypatch.setattr(settings, "twilio_auth_token", SecretStr(token))
    monkeypatch.setattr(settings, "twilio_account_sid", "ACtest")
    monkeypatch.setattr(settings, "staff_number", "+15550100000")
    return TestClient(app), RequestValidator(token)


def signed(phone, path="voice", sid="CA1", **kw):
    client, v = phone
    data = dict(AccountSid="ACtest", CallSid=sid, **kw)
    route = "/twilio/" + path
    return client.post(
        route,
        data=data,
        headers={
            "X-Twilio-Signature": v.compute_signature(settings.public_url + route, data)
        },
    )


def socket(phone):
    client, v = phone
    path = (
        ET.fromstring(signed(phone).text)
        .find(".//Stream")
        .attrib["url"]
        .split("localhost")[1]
    )
    return client.websocket_connect(
        path,
        headers={
            "X-Twilio-Signature": v.compute_signature(settings.public_url + path, {})
        },
    )


def start(ws):
    ws.send_json(
        dict(
            event="start",
            sequenceNumber="1",
            start=dict(accountSid="ACtest", callSid="CA1", streamSid="M"),
        )
    )


def test_signed_replay_and_hangup(phone):
    for path in ("voice", "status", "finish"):
        assert phone[0].post("/twilio/" + path).status_code == 403
    assert signed(phone).text == signed(phone).text
    assert signed(phone, "status", CallStatus="completed").status_code == 200
    with SessionLocal() as db:
        assert db.get(Call, "CA1").state == "disconnected"
        assert db.query(Event).count() == 2


def test_socket(phone, monkeypatch):
    async def mock(sid, key, pcm, digit):
        assert digit == "2"
        return b"audio", True

    monkeypatch.setitem(app.state._state, "handle", mock)
    with socket(phone) as ws:
        start(ws)
        ws.send_json(
            dict(event="dtmf", sequenceNumber="2", streamSid="M", dtmf={"digit": "2"})
        )
        assert ws.receive_json()["event"] == "media"
        assert ws.receive_json()["event"] == "mark"
        ws.send_json(
            dict(event="mark", sequenceNumber="3", streamSid="M", mark={"name": "2"})
        )
    assert "<Dial>" in signed(phone, "finish").text


def test_segmentation():
    v = Segmenter()
    assert v.feed(b"\xff" * 64000) == b""
    assert v.feed(b"\x00" * 160) is None
    pcm = v.feed(b"\xff" * 5600)
    assert pcm8(wav(pcm)) == pcm


def test_audio_order(phone, monkeypatch):
    import base64

    from app.models.order import Line, Order
    from app.services.speech import Mock

    transcript = iter(["two cokes", "done", "yes"])
    monkeypatch.setattr(Mock, "hear", lambda *args: (next(transcript), 0.9))
    with socket(phone) as ws:
        start(ws)
        seq = 1

        def send(event, **data):
            nonlocal seq
            seq += 1
            ws.send_json(
                dict(event=event, sequenceNumber=str(seq), streamSid="M", **data)
            )

        def ack():
            assert ws.receive_json()["event"] == "media"
            send("mark", mark=ws.receive_json()["mark"])

        send("dtmf", dtmf={"digit": "1"})
        ack()
        for _ in range(3):
            for fragment in [b"\x00" * 2000, b"\xff" * 5600]:
                send("media", media={"payload": base64.b64encode(fragment).decode()})
            ack()
        assert ws.receive()["type"] == "websocket.close"
    with SessionLocal() as db:
        assert db.query(Order).one().total == 420
        assert db.query(Line).one().quantity == 2
    assert "Hangup" in signed(phone, "finish").text


def test_bad_upgrade_and_rebind(phone):
    from starlette.websockets import WebSocketDisconnect

    from app.api.routes.twilio import bind

    with (
        pytest.raises(WebSocketDisconnect),
        phone[0].websocket_connect("/twilio/media/invalid"),
    ):
        pytest.fail("unsigned socket")
    signed(phone)
    with SessionLocal() as db:
        nonce = db.get(Call, "CA1").data["nonce"]
    assert not bind("CA1", "m", "wrong")
    assert bind("CA1", "m", nonce)
    assert not bind("CA1", "other", nonce)


def test_low_confidence(phone, monkeypatch):
    import asyncio

    from app.services.conversation import handle
    from app.services.speech import Mock

    signed(phone)
    monkeypatch.setattr(Mock, "hear", lambda *args: ("yes", 0.1))
    asyncio.run(handle("CA1", "1", b"", "1"))
    asyncio.run(handle("CA1", "2", b"00", ""))
    with SessionLocal() as db:
        call = db.get(Call, "CA1")
        assert call.state == "correction" and not call.data["cart"]


def test_keypad_selection_discards_partial_speech(phone, monkeypatch):
    import base64

    received = []

    async def handler(sid, key, pcm, digit):
        received.append((pcm, digit))
        return b"audio", digit == "0" or bool(pcm)

    monkeypatch.setitem(app.state._state, "handle", handler)
    with socket(phone) as ws:
        start(ws)

        def send(seq, event, **data):
            ws.send_json(
                dict(event=event, sequenceNumber=str(seq), streamSid="M", **data)
            )

        def audio(seq, fragment):
            send(seq, "media", media={"payload": base64.b64encode(fragment).decode()})

        audio(2, b"\x00" * 1600)
        send(3, "dtmf", dtmf={"digit": "1"})
        assert ws.receive_json()["event"] == "media"
        send(4, "mark", mark=ws.receive_json()["mark"])
        audio(5, b"\xff" * 5600)
        send(6, "dtmf", dtmf={"digit": "0"})
        assert ws.receive_json()["event"] == "media"
        send(7, "mark", mark=ws.receive_json()["mark"])
        assert ws.receive()["type"] == "websocket.close"
    assert received == [(b"", "1"), (b"", "0")]
