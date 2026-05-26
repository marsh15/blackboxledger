from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.metrics import InferenceLogRead
from app.services.metrics_service import MetricsService

router = APIRouter(prefix="/logs", tags=["logs"])


@router.get("", response_model=list[InferenceLogRead])
def logs(
    limit: int = Query(default=50, ge=1, le=200),
    status: str | None = None,
    search: str | None = None,
    db: Session = Depends(get_db),
):
    return MetricsService(db).recent_logs(limit, status, search)


@router.get("/{log_id}", response_model=InferenceLogRead)
def log_detail(log_id: UUID, db: Session = Depends(get_db)):
    log = MetricsService(db).get_log(log_id)
    if not log:
        raise HTTPException(status_code=404, detail="Log not found")
    return log
