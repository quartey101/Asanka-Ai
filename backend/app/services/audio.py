"""8 kHz Twilio μ-law. Keep at most twelve seconds per segment."""

import io
import wave

import audioop


def wav(pcm: bytes) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as f:
        f.setparams((1, 2, 8000, 0, "NONE", ""))
        f.writeframes(pcm)
    return buf.getvalue()


def pcm8(data: bytes) -> bytes:
    with wave.open(io.BytesIO(data), "rb") as f:
        if f.getnchannels() != 1 or f.getsampwidth() != 2:
            raise ValueError("16-bit mono WAV required")
        return audioop.ratecv(
            f.readframes(f.getnframes()), 2, 1, f.getframerate(), 8000, None
        )[0]


class Segmenter:
    def __init__(self) -> None:
        self.samples = bytearray()
        self.silence = 0

    def feed(self, fragment: bytes) -> bytes | None:
        pcm = audioop.ulaw2lin(fragment, 2)
        voiced = audioop.rms(pcm, 2) > 350
        self.silence = 0 if voiced else self.silence + len(fragment)
        if voiced or self.samples:
            self.samples.extend(pcm)
        if len(self.samples) >= 192000 or self.silence >= (
            5600 if self.samples else 64000
        ):
            result = bytes(self.samples)
            self.__init__()
            return result
        return None
