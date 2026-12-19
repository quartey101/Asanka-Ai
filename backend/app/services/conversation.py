import asyncio
import hashlib
import json
import logging
from time import perf_counter

from app.core.database import SessionLocal
from app.models.order import Call, Event
from app.services.dialog import TERMINAL, Turn, picks, step
from app.services.orders import catalog, confirm
from app.services.speech import providers, timed
from app.services.translate import LANGS, detect, protected


def context(sid: str) -> tuple[str, str, list[str]]:
    with SessionLocal() as db:
        call = db.get_one(Call, sid)
        names = []
        for d in catalog(db).values():
            names.extend([d.name, *d.aliases, *(o.name for o in d.options)])
        return call.state, call.language, names


def advance(sid: str, key: str, text: str, language: str | None = None) -> Turn:
    start = perf_counter()
    with SessionLocal.begin() as db:
        call = db.get_one(Call, sid, with_for_update=True)
        if (
            call.state in TERMINAL
            or db.query(Event).filter_by(sid=sid, key=key).first()
        ):
            raise ValueError("closed or duplicate")
        if language in LANGS:
            call.language = language
            result = Turn(
                "taking",
                {"cart": call.data.get("cart", [])},
                "language",
                "What would you like? Say staff for help.",
            )
        elif call.state == "language" and text != "staff":
            tries = call.data.get("tries", 0) + 1
            result = (
                Turn(
                    "language",
                    {"tries": tries},
                    "clarify",
                    "Please select a language from 1 to 6.",
                )
                if tries < 3
                else Turn("handoff", {}, "handoff", "Please hold.")
            )
        else:
            result = step(call.state, call.data, text, catalog(db))
            if result.state == "completion":
                try:
                    confirm(db, call, picks(call.data), call.data["quote"])
                except ValueError:
                    result = Turn(
                        "handoff",
                        call.data,
                        "handoff",
                        "The menu changed. Please hold for staff.",
                    )
        call.state = result.state
        call.data = result.data
        db.add(Event(sid=sid, key=key, kind=result.intent))
    logging.info(
        json.dumps({"operation": "turn_db", "ms": 1000 * (perf_counter() - start)})
    )
    return result


def record_latency(sid: str, key: str, ms: float) -> None:
    with SessionLocal.begin() as db:
        db.query(Event).filter_by(sid=sid, key=key).update({"ms": ms})


async def handle(sid: str, key: str, pcm: bytes, digit: str) -> tuple[bytes, bool]:
    started = perf_counter()
    trace = hashlib.sha256(sid.encode()).hexdigest()[:12]
    state, lang, names = await asyncio.to_thread(context, sid)
    selected = LANGS[int(digit) - 1] if digit in tuple("123456") else None
    text = "staff" if digit == "0" else ""
    if pcm:
        try:
            p = providers(lang)
            raw, confidence = await asyncio.to_thread(
                timed, "asr", trace, p.stt.hear, pcm, lang
            )
            if confidence is None or confidence >= 0.70:
                if state == "language":
                    selected = detect(raw)
                    text = "staff" if raw.strip().lower() in ("staff", "human") else ""
                else:
                    text = await asyncio.to_thread(
                        timed,
                        "translate_in",
                        trace,
                        protected,
                        p.translator,
                        raw,
                        lang,
                        "en",
                        names,
                    )
        except Exception as error:
            logging.warning(json.dumps({"speech_error": type(error).__name__}))
    result = await asyncio.to_thread(advance, sid, key, text, selected)
    lang = selected or lang
    p = providers(lang)
    prompt = await asyncio.to_thread(
        timed,
        "translate_out",
        trace,
        protected,
        p.translator,
        result.prompt,
        "en",
        lang,
        names,
    )
    audio = await asyncio.to_thread(timed, "tts", trace, p.tts.speak, prompt, lang)
    await asyncio.to_thread(record_latency, sid, key, 1000 * (perf_counter() - started))
    return audio, result.state in TERMINAL
