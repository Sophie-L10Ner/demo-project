import asyncio
import io
import time
import wave
import structlog
from piper import PiperVoice

logger = structlog.get_logger()

MODEL_PATH = "piper_models/en_US-amy-medium.onnx"

# Loaded once at startup, reused for every request
_voice: PiperVoice | None = None


def load_voice() -> PiperVoice:
    global _voice
    t = time.monotonic()
    _voice = PiperVoice.load(MODEL_PATH)
    logger.info("piper.model_loaded", elapsed_ms=int((time.monotonic() - t) * 1000))
    return _voice


def get_voice() -> PiperVoice:
    return _voice


def _synthesize_blocking(text: str) -> bytes:
    """Runs in a thread — Piper synthesis is synchronous/CPU-bound."""
    buf = io.BytesIO()
    wf = wave.open(buf, "wb")
    _voice.synthesize_wav(text, wf)
    wf.close()
    return buf.getvalue()


async def synthesize_speech(text: str) -> tuple[bytes, int]:
    """
    Returns (audio_bytes_wav, elapsed_ms).
    Runs Piper in a thread pool to avoid blocking the event loop.
    """
    start = time.monotonic()
    loop = asyncio.get_event_loop()
    audio_bytes = await loop.run_in_executor(None, _synthesize_blocking, text)
    elapsed_ms = int((time.monotonic() - start) * 1000)

    logger.info("piper.synthesized",
                audio_size_bytes=len(audio_bytes),
                elapsed_ms=elapsed_ms)

    return audio_bytes, elapsed_ms
