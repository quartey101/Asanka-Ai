import json
import logging
from dataclasses import dataclass
from time import perf_counter
from typing import Protocol

import audioop
import httpx
import speech_recognition as sr
from google.cloud import texttospeech as tts

from app.core.config import get_settings
from app.services.audio import pcm8, wav
from app.services.translate import (
    LANGS,
    WEST,
    GoogleTranslate,
    KhayaTranslate,
    Translator,
)


class STT(Protocol):
    def hear(self, pcm: bytes, lang: str) -> tuple[str, float | None]: ...


class TTS(Protocol):
    def speak(self, text: str, lang: str) -> bytes: ...


class GoogleSpeech:
    def hear(self, pcm: bytes, lang: str) -> tuple[str, float | None]:
        response = sr.Recognizer().recognize_google_cloud(
            sr.AudioData(pcm, 8000, 2), language_code=WEST[lang], show_all=True
        )
        best = [r.alternatives[0] for r in response.results if r.alternatives]
        return " ".join(b.transcript for b in best), min(
            (b.confidence for b in best if b.confidence), default=None
        )

    def speak(self, text: str, lang: str) -> bytes:
        result = tts.TextToSpeechClient().synthesize_speech(
            input=tts.SynthesisInput(text=text),
            voice=tts.VoiceSelectionParams(language_code=WEST[lang]),
            audio_config=tts.AudioConfig(
                audio_encoding=tts.AudioEncoding.LINEAR16, sample_rate_hertz=8000
            ),
            timeout=6,
        )
        return audioop.lin2ulaw(pcm8(result.audio_content), 2)


class Khaya(KhayaTranslate):
    def hear(self, pcm: bytes, lang: str) -> tuple[str, float | None]:
        result = (
            httpx.post(
                "https://api.khaya.ai/asr/v1/transcribe",
                params={"language": lang},
                headers=self.headers | {"Content-Type": "audio/wav"},
                content=wav(pcm),
                timeout=8,
            )
            .raise_for_status()
            .json()
        )
        return result["text"], None

    def speak(self, text: str, lang: str) -> bytes:
        result = httpx.post(
            "https://api.khaya.ai/tts/v1/synthesize",
            headers=self.headers,
            json={"text": text, "language": lang, "format": "wav"},
            timeout=8,
        ).raise_for_status()
        return audioop.lin2ulaw(pcm8(result.content), 2)


class Mock:
    def __init__(self, transcript: str = ""):
        self.transcript = transcript

    def hear(self, pcm: bytes, lang: str) -> tuple[str, float | None]:
        return self.transcript, None

    def speak(self, text: str, lang: str) -> bytes:
        return b"\xff" * 800

    def translate(self, text: str, source: str, target: str) -> str:
        return text


@dataclass
class Providers:
    stt: STT
    tts: TTS
    translator: Translator


def providers(lang: str) -> Providers:
    settings = get_settings()
    if lang not in LANGS:
        raise ValueError("unsupported language")
    if settings.speech_mode == "mock":
        mock = Mock()
        return Providers(mock, mock, mock)
    if settings.speech_mode != "live":
        raise ValueError("invalid speech mode")
    if lang in WEST:
        google = GoogleSpeech()
        return Providers(google, google, GoogleTranslate())
    if not settings.khaya_api_key:
        raise ValueError("missing Khaya credentials")
    k = Khaya(settings.khaya_api_key.get_secret_value())
    return Providers(k, k, k)


def timed[T](operation: str, call: str, func, *args) -> T:
    start = perf_counter()
    try:
        return func(*args)
    finally:
        logging.info(
            json.dumps(
                {
                    "operation": operation,
                    "call": call,
                    "ms": round(1000 * (perf_counter() - start), 1),
                }
            )
        )
