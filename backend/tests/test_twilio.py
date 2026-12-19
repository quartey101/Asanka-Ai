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

    monkeypatch.setattr(app.state, "handle", mock, raising=False)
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
