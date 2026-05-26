import json
from contextlib import nullcontext

from app.core.config import Settings
from app.workers import ingestion_worker


class FakeClient:
    def __init__(self, attempts=1):
        self.attempts = attempts
        self.acked = []
        self.dead_letters = []

    def xack(self, stream, group, message_id):
        self.acked.append((stream, group, message_id))

    def xadd(self, stream, fields):
        self.dead_letters.append((stream, fields))

    def xpending_range(self, *_args, **_kwargs):
        return [{"times_delivered": self.attempts}]


def settings():
    return Settings(
        database_url="sqlite+pysqlite:///:memory:",
        redis_ingestion_stream="events",
        redis_ingestion_group="workers",
        redis_ingestion_dead_letter_stream="dead",
    )


def test_worker_acknowledges_only_successful_write(monkeypatch):
    class Writer:
        def __init__(self, _db):
            pass

        def write(self, payload):
            return type("Log", (), {"request_id": payload["request_id"], "status": "success"})()

    monkeypatch.setattr(ingestion_worker, "SessionLocal", lambda: nullcontext(object()))
    monkeypatch.setattr(ingestion_worker, "InferenceLogWriter", Writer)
    client = FakeClient()
    assert ingestion_worker.process_event(
        client, settings(), "1-0", {"payload": json.dumps({"request_id": "req"})}
    )
    assert client.acked == [("events", "workers", "1-0")]
    assert client.dead_letters == []


def test_worker_dead_letters_after_max_attempts(monkeypatch):
    class Writer:
        def __init__(self, _db):
            pass

        def write(self, _payload):
            raise RuntimeError("database offline")

    monkeypatch.setattr(ingestion_worker, "SessionLocal", lambda: nullcontext(object()))
    monkeypatch.setattr(ingestion_worker, "InferenceLogWriter", Writer)
    client = FakeClient(attempts=3)
    assert not ingestion_worker.process_event(client, settings(), "2-0", {"payload": "{}"})
    assert client.acked == [("events", "workers", "2-0")]
    assert client.dead_letters[0][0] == "dead"
