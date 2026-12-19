from types import SimpleNamespace as Obj
from unittest.mock import Mock as Stub

import httpx
import pytest
import speech_recognition as sr

from app.core.config import get_settings
from app.services.audio import wav
from app.services.speech import GoogleSpeech, Khaya, Mock, providers
from app.services.translate import GoogleTranslate, detect, protected
from tools.benchmark import run


def test_routes_and_detection(monkeypatch):
    assert detect("Je voudrais Coke") == "fr"
    assert detect("Me pɛ jollof rice") == "twi"
    assert detect("Ga") == "gaa"
    assert providers("es").tts.speak("x", "es")
    monkeypatch.setattr(get_settings(), "speech_mode", "live")
    assert isinstance(providers("es").translator, GoogleTranslate)
    with pytest.raises(ValueError):
        providers("gaa")


def test_protection():
    assert protected(Mock(), "Coke 12", "en", "fr", ["Coke"]) == "Coke 12"
    with pytest.raises(ValueError):
        protected(Stub(translate=lambda *a: "changed"), "Coke", "fr", "en", ["Coke"])


def test_google(monkeypatch):
    alt = Obj(transcript="hello", confidence=0.7)
    monkeypatch.setattr(
        sr.Recognizer,
        "recognize_google_cloud",
        lambda *a, **kw: Obj(results=[Obj(alternatives=[alt])]),
    )
    assert GoogleSpeech().hear(b"00", "en") == ("hello", 0.7)


def test_khaya(monkeypatch):
    def post(url, **kw):
        if "transcribe" in url:
            assert kw["content"].startswith(b"RIFF")
            return Stub(raise_for_status=lambda: Obj(json=lambda: {"text": "x"}))
        if "translate" in url:
            assert kw["json"]["lang"] == "eng-gaa"
            return Stub(raise_for_status=lambda: Obj(json=lambda: "y"))
        return Stub(raise_for_status=lambda: Obj(content=wav(b"00")))

    monkeypatch.setattr(httpx, "post", post)
    k = Khaya("fixture")
    assert k.hear(b"00", "gaa") == ("x", None)
    assert k.translate("x", "en", "gaa") == "y"
    assert len(k.speak("y", "gaa")) == 1


def test_benchmark(tmp_path):
    (tmp_path / "en").mkdir()
    (tmp_path / "en/a.wav").write_bytes(wav(b"00"))
    (tmp_path / "en/a.txt").write_text("hello")
    assert run(tmp_path)["en"]["wer"] == 1


def test_google_translation_and_tts(monkeypatch):
    import app.services.speech as speech
    import app.services.translate as translation

    session = Stub()
    session.__enter__ = lambda s: s
    session.__exit__ = lambda *a: None
    session.post.return_value.json.return_value = {
        "data": {"translations": [{"translatedText": "yes"}]}
    }
    monkeypatch.setattr(translation.google.auth, "default", lambda **k: (None, None))
    monkeypatch.setattr(translation, "AuthorizedSession", lambda creds: session)
    assert GoogleTranslate().translate("oui", "fr", "en") == "yes"
    client = Stub()
    client.synthesize_speech.return_value.audio_content = wav(b"00")
    monkeypatch.setattr(speech.tts, "TextToSpeechClient", lambda: client)
    assert len(GoogleSpeech().speak("yes", "en")) == 1
