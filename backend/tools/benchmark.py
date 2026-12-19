"""Each locale directory contains paired .wav and .txt references."""

import json
import sys
from pathlib import Path
from time import perf_counter

from jiwer import process_words

from app.services.audio import pcm8
from app.services.speech import providers
from app.services.translate import LANGS


def run(folder: Path) -> dict:
    report = {}
    for lang in LANGS:
        edits = words = errors = 0
        times = []
        for path in sorted((folder / lang).glob("*.wav")):
            reference = path.with_suffix(".txt").read_text().strip().casefold()
            if not reference:
                raise ValueError("empty reference")
            pcm = pcm8(path.read_bytes())
            start = perf_counter()
            try:
                hypothesis, _ = providers(lang).stt.hear(pcm, lang)
            except Exception:
                errors += 1
                hypothesis = ""
            times.append(1000 * (perf_counter() - start))
            result = process_words(reference, hypothesis.strip().casefold())
            edits += result.insertions + result.deletions + result.substitutions
            words += len(reference.split())
        report[lang] = dict(
            clips=len(times),
            errors=errors,
            wer=edits / words if words else None,
            ms=times,
        )
    return report


if __name__ == "__main__":
    from app.core.config import get_settings

    print(
        json.dumps(
            {"mode": get_settings().speech_mode, "locales": run(Path(sys.argv[1]))}
        )
    )
