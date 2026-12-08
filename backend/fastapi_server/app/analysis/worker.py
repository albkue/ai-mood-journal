"""
Postgres-backed analysis worker (ADR-002).

Run as a separate process using the same backend image:
    python -m app.analysis.worker

Polls journal_entries with FOR UPDATE SKIP LOCKED every POLL_INTERVAL_SECONDS,
calls ml_service in batches of up to BATCH_SIZE, and persists via AnalysisService.
"""
import logging
import os
import signal
import time
from typing import Optional

from app.analysis.service import AnalysisService, analysis_service
from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.logging import setup_logging

logger = logging.getLogger(__name__)

_stop_requested = False


def _handle_stop(signum, _frame):
    global _stop_requested
    _stop_requested = True
    logger.info("Worker received shutdown signal", extra={"signal": signum})


def run_once(service: Optional[AnalysisService] = None, batch_size: int = 10) -> int:
    """Process one batch in a fresh DB session. Returns number of entries touched."""
    svc = service or analysis_service
    db = SessionLocal()
    try:
        return svc.process_batch(db, batch_size=batch_size)
    except Exception as exc:
        db.rollback()
        logger.warning("Worker iteration error", extra={"error_type": type(exc).__name__})
        return 0
    finally:
        db.close()


def main() -> None:
    settings = get_settings()
    setup_logging(settings.log_level)

    poll_interval = float(os.getenv("WORKER_POLL_INTERVAL", "2.0"))
    batch_size = int(os.getenv("WORKER_BATCH_SIZE", "10"))

    signal.signal(signal.SIGTERM, _handle_stop)
    signal.signal(signal.SIGINT, _handle_stop)

    logger.info(
        "Analysis worker started",
        extra={"ml_mode": settings.ml_mode, "poll_interval": poll_interval, "batch_size": batch_size},
    )

    while not _stop_requested:
        processed = run_once(batch_size=batch_size)
        if processed == 0:
            time.sleep(poll_interval)

    logger.info("Analysis worker stopped")


if __name__ == "__main__":
    main()
