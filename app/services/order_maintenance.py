"""One sweep scans expired orders with a bounded page size, without retry starvation."""
import logging
import time

from app.services.payment import PaymentService

logger = logging.getLogger(__name__)


def expire_sweep(session_factory, *, batch_size=100):
    if not 1 <= batch_size <= 1000:
        raise ValueError("batch_size must be between 1 and 1000")
    after_id = 0
    cancelled = skipped = 0
    while True:
        with session_factory() as db:
            result = PaymentService(db).expire(batch_size, after_id)
        cancelled += len(result["cancelled_order_ids"])
        skipped += len(result["skipped_order_ids"])
        if result["skipped_order_ids"]:
            logger.warning("Orders needing expiry reconciliation: %s", result["skipped_order_ids"])
        cursor = result["next_after_id"]
        if cursor is None:
            return {"cancelled": cancelled, "skipped": skipped}
        after_id = cursor


def run_worker(session_factory, *, interval_seconds=60, batch_size=100):
    if not 10 <= interval_seconds <= 3600:
        raise ValueError("interval_seconds must be between 10 and 3600")
    if not 1 <= batch_size <= 1000:
        raise ValueError("batch_size must be between 1 and 1000")
    while True:
        try:
            result = expire_sweep(session_factory, batch_size=batch_size)
            logger.info("Order expiry sweep: %s", result)
        except Exception as exc:
            # Report class only, avoiding connection strings or customer details in SQL exceptions.
            logger.error("Order expiry sweep failed (%s); retrying next interval", type(exc).__name__)
        time.sleep(interval_seconds)
