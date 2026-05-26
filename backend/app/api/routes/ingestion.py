import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.models.conversation import Conversation
from app.schemas.ingestion import InferenceLogIn, IngestionAccepted
from app.services.ingestion_service import IngestionService

router = APIRouter(prefix="/ingest", tags=["ingestion"])


def require_ingestion_key(
    x_ingestion_key: Annotated[str | None, Header(alias="X-Ingestion-Key")] = None,
) -> None:
    if not x_ingestion_key or not secrets.compare_digest(
        x_ingestion_key, get_settings().ingestion_api_key
    ):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid ingestion key")


def validate_conversation(payload: InferenceLogIn, db: Session) -> None:
    if payload.conversation_id and db.get(Conversation, payload.conversation_id) is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="conversation_id does not reference an existing conversation",
        )


@router.post("/inference-log", response_model=IngestionAccepted)
def ingest_inference_log(
    payload: InferenceLogIn,
    _authenticated: None = Depends(require_ingestion_key),
    db: Session = Depends(get_db),
):
    validate_conversation(payload, db)
    IngestionService().enqueue(payload)
    return IngestionAccepted(accepted=True, request_id=payload.request_id)


@router.post("/batch")
def ingest_batch(
    payloads: list[InferenceLogIn],
    _authenticated: None = Depends(require_ingestion_key),
    db: Session = Depends(get_db),
):
    service = IngestionService()
    for payload in payloads:
        validate_conversation(payload, db)
        service.enqueue(payload)
    return {"accepted": True, "count": len(payloads)}
