"""Background worker: drains the webhook queue, reconciles planned bills, runs the daily resync.

Run with ``python -m app.worker`` (the ``worker`` service in docker compose).
"""

import datetime
import logging
import sys
from zoneinfo import ZoneInfo

import httpx
from apscheduler.schedulers.blocking import BlockingScheduler
from sqlalchemy import select

from app.config import get_settings
from app.db import get_session_factory
from app.models import PluggyItem, User
from app.pluggy.client import PluggyError, PluggyNotConfiguredError, get_pluggy_client
from app.pluggy.events import process_next_event
from app.pluggy.sync import sync_item
from app.services.planning import auto_reconcile

logger = logging.getLogger(__name__)

EVENTS_PER_RUN = 50
QUEUE_INTERVAL_SECONDS = 5
RECONCILE_INTERVAL_MINUTES = 10
# Pluggy refreshes items during the night; 06:00 local picks up that day's data.
DAILY_RESYNC_HOUR = 6


def drain_events() -> None:
    """Process due webhook events until the queue is empty or the batch limit is hit."""
    client = get_pluggy_client()
    with get_session_factory()() as session:
        for _ in range(EVENTS_PER_RUN):
            if not process_next_event(session, client):
                return


def resync_all_items() -> None:
    """Re-read recent data of every active item, in case a webhook was lost."""
    client = get_pluggy_client()
    with get_session_factory()() as session:
        items = list(session.scalars(select(PluggyItem).where(PluggyItem.status != "DELETED")))
        for item in items:
            try:
                sync_item(session, client, item)
            except (PluggyError, httpx.HTTPError):
                session.rollback()
                logger.exception("Daily resync failed for item %s", item.pluggy_item_id)


def reconcile_planned() -> None:
    """Mark planned bills paid by the transactions that unambiguously pay them."""
    today = datetime.datetime.now(ZoneInfo(get_settings().timezone)).date()
    with get_session_factory()() as session:
        for user_id in session.scalars(select(User.id)).all():
            payments = auto_reconcile(session, user_id, today)
            session.commit()
            if payments:
                logger.info("Reconciled %d planned bill(s) for user %s", len(payments), user_id)


def main() -> None:
    """Start the scheduler and block forever."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    settings = get_settings()
    try:
        get_pluggy_client()
    except PluggyNotConfiguredError:
        # Exit cleanly (code 0) so `restart: on-failure` doesn't loop until it's configured.
        logger.warning("Pluggy is not configured (LUMEN_PLUGGY_CLIENT_ID/_SECRET); worker idle")
        sys.exit(0)
    scheduler = BlockingScheduler(timezone=settings.timezone)
    scheduler.add_job(
        drain_events,
        "interval",
        seconds=QUEUE_INTERVAL_SECONDS,
        max_instances=1,
        coalesce=True,
    )
    scheduler.add_job(
        reconcile_planned,
        "interval",
        minutes=RECONCILE_INTERVAL_MINUTES,
        max_instances=1,
        coalesce=True,
    )
    scheduler.add_job(
        resync_all_items,
        "cron",
        hour=DAILY_RESYNC_HOUR,
        max_instances=1,
        coalesce=True,
    )
    logger.info("Lumen worker started")
    scheduler.start()


if __name__ == "__main__":
    main()
