import asyncio
import logging
import random

logger = logging.getLogger(__name__)

_FAILURE_RATE = 0.10

_MIN_DELAY = 10
_MAX_DELAY = 30


async def simulate_processing(document_id: str, title: str, content: str) -> str:
    delay = random.uniform(_MIN_DELAY, _MAX_DELAY)
    word_count = len(content.split())
    char_count = len(content)

    logger.info(
        "[processor] Starting document=%s title=%r words=%d delay=%.1fs",
        document_id,
        title,
        word_count,
        delay,
    )

    await asyncio.sleep(delay)

    # Simulate random failure
    if random.random() < _FAILURE_RATE:
        raise RuntimeError(
            f"Simulated processing failure for document '{document_id}' "
            f"(random {_FAILURE_RATE*100:.0f}% failure rate)."
        )

    summary = (
        f"[Mock Summary] Document '{title}' contains {word_count} words "
        f"({char_count} characters). Key themes identified: data processing, "
        f"async workflows, and document management. "
        f"This summary was generated in {delay:.1f}s."
    )

    logger.info("[processor] Completed document=%s", document_id)
    return summary
