import time
import structlog
from openai import AsyncOpenAI

logger = structlog.get_logger()

VOICE = "shimmer"       # Warm, calm — best for bedtime
MODEL = "tts-1"         # Lower latency vs tts-1-hd; quality sufficient for toddlers
SPEED = 0.9             # Slightly slower — better for ages 2-4
FORMAT = "mp3"


async def synthesize_speech(client: AsyncOpenAI, text: str) -> tuple[bytes, int]:
    """
    Returns (audio_bytes, elapsed_ms).
    """
    start = time.monotonic()

    response = await client.audio.speech.create(
        model=MODEL,
        voice=VOICE,
        input=text,
        speed=SPEED,
        response_format=FORMAT,
    )

    audio_bytes = response.content
    elapsed_ms = int((time.monotonic() - start) * 1000)

    logger.info("tts.synthesized",
                audio_size_bytes=len(audio_bytes),
                elapsed_ms=elapsed_ms)

    return audio_bytes, elapsed_ms
