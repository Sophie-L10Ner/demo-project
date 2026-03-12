import hashlib
import time
import structlog
from openai import AsyncOpenAI

logger = structlog.get_logger()


async def check_content(client: AsyncOpenAI, text: str) -> tuple[bool, str | None, int]:
    """
    Returns (flagged, flag_reason, elapsed_ms).
    """
    start = time.monotonic()
    try:
        response = await client.moderations.create(input=text)
        elapsed_ms = int((time.monotonic() - start) * 1000)
        result = response.results[0]

        if result.flagged:
            # Find the highest-scoring flagged category
            categories = result.categories.model_dump()
            scores = result.category_scores.model_dump()
            flagged_cats = [cat for cat, val in categories.items() if val]
            reason = max(flagged_cats, key=lambda c: scores.get(c, 0)) if flagged_cats else "unknown"
            logger.warning("moderation.flagged", reason=reason)
            return True, reason, elapsed_ms

        return False, None, elapsed_ms

    except Exception as e:
        elapsed_ms = int((time.monotonic() - start) * 1000)
        logger.error("moderation.error", error=str(e))
        # Fail open on moderation errors — log but don't block
        return False, None, elapsed_ms


def hash_input(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()
