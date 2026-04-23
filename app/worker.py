import asyncio
import logging
from datetime import datetime, timezone

from bson import ObjectId

from app.config import settings
from app.database import get_collection
from app.schemas.document import DocumentStatus
from app.services.cache import set_cached_summary
from app.services.processor import simulate_processing
from app.services.rate_limiter import decrement_active_count

logger = logging.getLogger(__name__)


_job_queue: asyncio.Queue[str] = asyncio.Queue()
_worker_tasks: list[asyncio.Task] = []


async def enqueue_document(document_id: str) -> None:
    await _job_queue.put(document_id)
    logger.debug("Enqueued document_id=%s (queue size=%d)", document_id, _job_queue.qsize())


async def start_workers() -> None:
    global _worker_tasks
    logger.info("Starting %d background worker(s).", settings.worker_pool_size)
    _worker_tasks = [
        asyncio.create_task(_worker_loop(worker_id=i), name=f"worker-{i}")
        for i in range(settings.worker_pool_size)
    ]


async def stop_workers() -> None:
    logger.info("Stopping background workers...")
    for task in _worker_tasks:
        task.cancel()
    await asyncio.gather(*_worker_tasks, return_exceptions=True)
    _worker_tasks.clear()
    logger.info("All background workers stopped.")


async def _worker_loop(worker_id: int) -> None:
    logger.info("Worker-%d started.", worker_id)
    while True:
        document_id: str = await _job_queue.get()
        try:
            await _process_document(document_id, worker_id)
        except asyncio.CancelledError:
            # Re-raise so the task actually cancels
            raise
        except Exception as exc:
            # Should never reach here — _process_document handles its own exceptions
            logger.error(
                "Worker-%d: unhandled exception for document=%s: %s",
                worker_id,
                document_id,
                exc,
                exc_info=True,
            )
        finally:
            _job_queue.task_done()


async def _process_document(document_id: str, worker_id: int) -> None:
    collection = get_collection("documents")
    now = datetime.now(timezone.utc)

    doc = await collection.find_one_and_update(
        {"_id": ObjectId(document_id), "status": DocumentStatus.QUEUED},
        {"$set": {"status": DocumentStatus.PROCESSING, "updated_at": now}},
        return_document=True,
    )

    if doc is None:
        logger.warning(
            "Worker-%d: document=%s not found or already claimed. Skipping.",
            worker_id,
            document_id,
        )
        return

    user_id = doc["user_id"]
    title = doc["title"]
    content = doc["content"]
    content_hash = doc["content_hash"]
    retry_count = doc.get("retry_count", 0)

    logger.info(
        "Worker-%d: processing document=%s user=%s retry=%d",
        worker_id,
        document_id,
        user_id,
        retry_count,
    )

    try:
        summary = await simulate_processing(document_id, title, content)

        await collection.update_one(
            {"_id": ObjectId(document_id)},
            {
                "$set": {
                    "status": DocumentStatus.COMPLETED,
                    "summary": summary,
                    "updated_at": datetime.now(timezone.utc),
                }
            },
        )
        logger.info("Worker-%d: document=%s COMPLETED.", worker_id, document_id)

        await set_cached_summary(content_hash, summary)
        await decrement_active_count(user_id)

    except Exception as exc:
        new_retry_count = retry_count + 1
        logger.warning(
            "Worker-%d: document=%s FAILED (attempt %d/%d): %s",
            worker_id,
            document_id,
            new_retry_count,
            settings.worker_max_retries,
            exc,
        )

        if new_retry_count < settings.worker_max_retries:
            backoff = settings.worker_retry_base_delay * (2 ** retry_count)
            logger.info(
                "Worker-%d: retrying document=%s in %.1fs",
                worker_id,
                document_id,
                backoff,
            )
            # Reset to queued so the atomic claim works on next attempt
            await collection.update_one(
                {"_id": ObjectId(document_id)},
                {
                    "$set": {
                        "status": DocumentStatus.QUEUED,
                        "retry_count": new_retry_count,
                        "updated_at": datetime.now(timezone.utc),
                    }
                },
            )
            await asyncio.sleep(backoff)
            await enqueue_document(document_id)
        else:
            await collection.update_one(
                {"_id": ObjectId(document_id)},
                {
                    "$set": {
                        "status": DocumentStatus.FAILED,
                        "retry_count": new_retry_count,
                        "error_message": str(exc),
                        "updated_at": datetime.now(timezone.utc),
                    }
                },
            )
            logger.error(
                "Worker-%d: document=%s marked FAILED after %d attempts.",
                worker_id,
                document_id,
                new_retry_count,
            )
            await decrement_active_count(user_id)
