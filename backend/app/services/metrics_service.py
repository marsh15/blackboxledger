from collections import Counter
from datetime import datetime, timedelta, timezone
from math import ceil

from sqlalchemy import String, cast, desc, or_, select
from sqlalchemy.orm import Session

from app.models.inference_log import InferenceLog
from app.schemas.metrics import LatencyBucket, MetricsSummary, ProviderModelBreakdown, TimeBucket


class MetricsService:
    def __init__(self, db: Session):
        self.db = db

    @staticmethod
    def _p95(latencies: list[int]) -> float | None:
        if not latencies:
            return None
        ordered = sorted(latencies)
        return float(ordered[max(0, ceil(len(ordered) * 0.95) - 1)])

    @staticmethod
    def _rollup(logs: list[InferenceLog]) -> dict:
        total = len(logs)
        success = sum(1 for log in logs if log.status == "success")
        cancelled = sum(1 for log in logs if log.status == "cancelled")
        errors = sum(1 for log in logs if log.status in {"error", "timeout"})
        latencies = [log.latency_ms for log in logs if log.latency_ms is not None]
        total_tokens = sum(log.total_tokens or 0 for log in logs)
        avg_latency = sum(latencies) / len(latencies) if latencies else None
        return {
            "total": total,
            "success": success,
            "errors": errors,
            "cancelled": cancelled,
            "error_rate": (errors / total) if total else 0,
            "success_rate": (success / total) if total else 0,
            "avg_latency": avg_latency,
            "p95_latency": MetricsService._p95(latencies),
            "total_tokens": total_tokens,
        }

    def _logs_between(self, start: datetime, end: datetime) -> list[InferenceLog]:
        return list(
            self.db.scalars(
                select(InferenceLog).where(
                    InferenceLog.created_at >= start,
                    InferenceLog.created_at < end,
                )
            ).all()
        )

    def _window_logs(self, hours: int, now: datetime | None = None) -> list[InferenceLog]:
        end = now or datetime.now(timezone.utc)
        return self._logs_between(end - timedelta(hours=hours), end)

    def summary(self, hours: int = 24, now: datetime | None = None) -> MetricsSummary:
        end = now or datetime.now(timezone.utc)
        start = end - timedelta(hours=hours)
        current = self._rollup(self._logs_between(start, end))
        previous = self._rollup(self._logs_between(start - timedelta(hours=hours), start))
        return MetricsSummary(
            total_requests=current["total"],
            success_count=current["success"],
            error_count=current["errors"],
            cancelled_count=current["cancelled"],
            error_rate=current["error_rate"],
            success_rate=current["success_rate"],
            avg_latency_ms=current["avg_latency"],
            p95_latency_ms=current["p95_latency"],
            total_tokens=current["total_tokens"],
            previous_total_requests=previous["total"],
            previous_success_rate=previous["success_rate"] if previous["total"] else None,
            previous_error_rate=previous["error_rate"] if previous["total"] else None,
            previous_avg_latency_ms=previous["avg_latency"],
            previous_p95_latency_ms=previous["p95_latency"],
        )

    def throughput(self, hours: int = 24) -> list[TimeBucket]:
        logs = self._window_logs(hours)
        counts = Counter(log.created_at.strftime("%Y-%m-%d %H:00") for log in logs)
        return [TimeBucket(bucket=bucket, count=count) for bucket, count in sorted(counts.items())]

    def recent_logs(
        self, limit: int = 50, status: str | None = None, search: str | None = None
    ) -> list[InferenceLog]:
        query = select(InferenceLog)
        if status and status != "all":
            query = query.where(InferenceLog.status == status)
        if search and search.strip():
            term = f"%{search.strip()}%"
            query = query.where(
                or_(
                    cast(InferenceLog.request_id, String).ilike(term),
                    cast(InferenceLog.conversation_id, String).ilike(term),
                    InferenceLog.provider.ilike(term),
                    InferenceLog.model.ilike(term),
                )
            )
        return list(
            self.db.scalars(query.order_by(desc(InferenceLog.created_at)).limit(limit)).all()
        )

    def get_log(self, log_id) -> InferenceLog | None:
        return self.db.get(InferenceLog, log_id)

    def latency_series(self, hours: int = 24) -> list[dict]:
        logs = sorted(self._window_logs(hours), key=lambda log: log.created_at)
        return [
            {
                "created_at": log.created_at.isoformat(),
                "latency_ms": log.latency_ms or 0,
                "status": log.status,
            }
            for log in logs
        ]

    def latency_buckets(self, hours: int = 24) -> list[LatencyBucket]:
        buckets: dict[str, list[int]] = {}
        for log in self._window_logs(hours):
            if log.latency_ms is None:
                continue
            key = log.created_at.strftime("%Y-%m-%d %H:00")
            buckets.setdefault(key, []).append(log.latency_ms)
        return [
            LatencyBucket(
                bucket=bucket,
                avg_latency_ms=sum(values) / len(values),
                p95_latency_ms=self._p95(values),
            )
            for bucket, values in sorted(buckets.items())
        ]

    def provider_breakdown(self, hours: int = 24) -> list[ProviderModelBreakdown]:
        groups: dict[tuple[str, str], list[InferenceLog]] = {}
        for log in self._window_logs(hours):
            groups.setdefault((log.provider, log.model), []).append(log)
        breakdown = []
        for (provider, model), logs in groups.items():
            latencies = [log.latency_ms for log in logs if log.latency_ms is not None]
            tokens = [log.total_tokens for log in logs if log.total_tokens is not None]
            errors = sum(1 for log in logs if log.status in {"error", "timeout"})
            breakdown.append(
                ProviderModelBreakdown(
                    provider=provider,
                    model=model,
                    requests=len(logs),
                    avg_latency_ms=(sum(latencies) / len(latencies)) if latencies else None,
                    error_rate=errors / len(logs),
                    avg_tokens=(sum(tokens) / len(tokens)) if tokens else None,
                )
            )
        return sorted(breakdown, key=lambda row: (-row.requests, row.provider, row.model))

    def errors(self, hours: int = 24) -> list[TimeBucket]:
        logs = [log for log in self._window_logs(hours) if log.status in {"error", "timeout"}]
        counts = Counter(log.created_at.strftime("%Y-%m-%d %H:00") for log in logs)
        return [TimeBucket(bucket=bucket, count=count) for bucket, count in sorted(counts.items())]
