import html
import re
from typing import Protocol

import google.auth
import httpx
from google.auth.transport.requests import AuthorizedSession

LANGS = ("en", "twi", "gaa", "ewe", "fr", "es")
WEST = {"en": "en-US", "fr": "fr-FR", "es": "es-ES"}


def detect(text: str) -> str | None:
    names = ("english", "twi", "ga", "ewe", "français", "español")
    aliases = dict(zip(names, LANGS, strict=True)) | {
        "french": "fr",
        "spanish": "es",
        "me pɛ": "twi",
        "je voudrais": "fr",
        "quiero": "es",
        "i want": "en",
    }
    hits = {
        v for k, v in aliases.items() if re.search(r"\b" + k + r"\b", text.casefold())
    }
    return hits.pop() if len(hits) == 1 else None


class Translator(Protocol):
    def translate(self, text: str, source: str, target: str) -> str: ...


class GoogleTranslate:
    def translate(self, text: str, source: str, target: str) -> str:
        creds, _ = google.auth.default(
            scopes=["https://www.googleapis.com/auth/cloud-translation"]
        )
        with AuthorizedSession(creds) as client:
            resp = client.post(
                "https://translation.googleapis.com/language/translate/v2",
                json={"q": text, "format": "text", "source": source, "target": target},
                timeout=6,
            )
            resp.raise_for_status()
            return html.unescape(
                resp.json()["data"]["translations"][0]["translatedText"]
            )


class KhayaTranslate:
    def __init__(self, token: str):
        self.headers = {"Authorization": "Bearer " + token}

    def translate(self, text: str, source: str, target: str) -> str:
        pair = "-".join("eng" if v == "en" else v for v in (source, target))
        result = (
            httpx.post(
                "https://api.khaya.ai/translate/v1/translate",
                headers=self.headers,
                json={"in": text, "lang": pair},
                timeout=6,
            )
            .raise_for_status()
            .json()
        )
        if not isinstance(result, str):
            raise ValueError("unexpected translation")
        return result


def protected(
    provider: Translator, text: str, source: str, target: str, names: list[str]
) -> str:
    if source == target:
        return text
    if "ZXQ" in text.upper():
        raise ValueError("reserved marker")
    keep = []

    def save(m: re.Match) -> str:
        keep.append(m[0])
        return f"ZXQ{len(keep)}QXZ"

    pattern = (
        r"\b(?:"
        + "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))
        + r"|\d+(?:\.\d+)?)\b"
    )
    masked = re.sub(pattern, save, text, flags=re.I) if names else text
    out = provider.translate(masked, source, target).strip()
    if not out:
        raise ValueError("empty translation")
    for i, value in enumerate(keep, 1):
        marker = f"ZXQ{i}QXZ"
        if out.count(marker) != 1:
            raise ValueError("lost menu token")
        out = out.replace(marker, value)
    return out
