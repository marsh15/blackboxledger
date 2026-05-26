from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.metrics import LatencyBucket, MetricsSummary, ProviderModelBreakdown, TimeBucket
from app.services.metrics_service import MetricsService

router = APIRouter(prefix="/metrics", tags=["metrics"])


@router.get("/summary", response_model=MetricsSummary)
def summary(hours: int = Query(default=24, ge=1, le=720), db: Session = Depends(get_db)):
    return MetricsService(db).summary(hours)


@router.get("/throughput", response_model=list[TimeBucket])
def throughput(hours: int = Query(default=24, ge=1, le=720), db: Session = Depends(get_db)):
    return MetricsService(db).throughput(hours)


@router.get("/latency")
def latency(hours: int = Query(default=24, ge=1, le=720), db: Session = Depends(get_db)):
    return MetricsService(db).latency_series(hours)


@router.get("/latency-buckets", response_model=list[LatencyBucket])
def latency_buckets(hours: int = Query(default=24, ge=1, le=720), db: Session = Depends(get_db)):
    return MetricsService(db).latency_buckets(hours)


@router.get("/providers", response_model=list[ProviderModelBreakdown])
def provider_breakdown(hours: int = Query(default=24, ge=1, le=720), db: Session = Depends(get_db)):
    return MetricsService(db).provider_breakdown(hours)


@router.get("/errors", response_model=list[TimeBucket])
def errors(hours: int = Query(default=24, ge=1, le=720), db: Session = Depends(get_db)):
    return MetricsService(db).errors(hours)
