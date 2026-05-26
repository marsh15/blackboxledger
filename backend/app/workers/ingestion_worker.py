import json
import logging
import os
import socket
from datetime import datetime, timezone

import redis

from app.core.config import Settings, get_settings
from app.core.database import SessionLocal
from app.services.ingestion_service import InferenceLogWriter

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("ingestion-worker")


def ensure_consumer_group(client, settings: Settings) -> None:
    try:
        client.xgroup_create(
            settings.redis_ingestion_stream,
            settings.redis_ingestion_group,
            id="0-0",
            mkstream=True,
        )
    except redis.ResponseError as exc:
        if "BUSYGROUP" not in str(exc):
            raise


def delivery_count(client, settings: Settings, message_id: str) -> int:
    pending = client.xpending_range(
        settings.redis_ingestion_stream,
        settings.redis_ingestion_group,
        min=message_id,
        max=message_id,
        count=1,
    )
    if not pending:
        return 1
    item = pending[0]
    return int(item.get("times_delivered", item.get("delivery_count", 1)))


def process_event(client, settings: Settings, message_id: str, fields: dict[str, str]) -> bool:
    try:
        payload = json.loads(fields["payload"])
        with SessionLocal() as db:
            log = InferenceLogWriter(db).write(payload)
        client.xack(settings.redis_ingestion_stream, settings.redis_ingestion_group, message_id)
        logger.info("Stored inference log request_id=%s status=%s", log.request_id, log.status)
        return True
    except Exception as exc:
        attempts = delivery_count(client, settings, message_id)
        if attempts >= settings.redis_max_delivery_attempts:
            client.xadd(
                settings.redis_ingestion_dead_letter_stream,
                {
                    "payload": fields.get("payload", ""),
                    "source_id": message_id,
                    "error": str(exc),
                    "failed_at": datetime.now(timezone.utc).isoformat(),
                },
            )
            client.xack(settings.redis_ingestion_stream, settings.redis_ingestion_group, message_id)
            logger.exception("Dead-lettered inference log message_id=%s", message_id)
        else:
            logger.exception("Failed inference log message_id=%s attempt=%s", message_id, attempts)
        return False


def run() -> None:
    settings = get_settings()
    client = redis.Redis.from_url(settings.redis_url, decode_responses=True)
    consumer = f"{socket.gethostname()}-{os.getpid()}"
    ensure_consumer_group(client, settings)
    logger.info("Ingestion worker listening on %s as %s", settings.redis_ingestion_stream, consumer)
    while True:
        claimed = client.xautoclaim(
            settings.redis_ingestion_stream,
            settings.redis_ingestion_group,
            consumer,
            min_idle_time=settings.redis_claim_idle_ms,
            start_id="0-0",
            count=10,
        )
        recovered = claimed[1] if len(claimed) > 1 else []
        if recovered:
            for message_id, fields in recovered:
                process_event(client, settings, message_id, fields)
            continue
        messages = client.xreadgroup(
            settings.redis_ingestion_group,
            consumer,
            {settings.redis_ingestion_stream: ">"},
            count=10,
            block=5000,
        )
        for _stream, entries in messages:
            for message_id, fields in entries:
                process_event(client, settings, message_id, fields)


if __name__ == "__main__":
    run()
