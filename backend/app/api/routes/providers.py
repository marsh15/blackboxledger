from fastapi import APIRouter

from app.schemas.chat import ProviderRead
from app.sdk.traced_llm import TracedLLM

router = APIRouter(prefix="/providers", tags=["providers"])


@router.get("", response_model=list[ProviderRead])
def providers() -> list[ProviderRead]:
    return TracedLLM().available_providers()
