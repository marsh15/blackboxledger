import json
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.database import SessionLocal, get_db
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.conversation_service import ConversationService
from app.sdk.traced_llm import InferenceCancelled, TracedLLM

router = APIRouter(prefix="/chat", tags=["chat"])


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def resolve_request(payload: ChatRequest) -> tuple[TracedLLM, str, str]:
    llm = TracedLLM()
    try:
        provider, model = llm.resolve_request(payload.provider, payload.model)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    return llm, provider, model


@router.post("", response_model=ChatResponse)
def chat(payload: ChatRequest, db: Session = Depends(get_db)):
    llm, provider, model = resolve_request(payload)
    service = ConversationService(db)
    conversation = (
        service.get_conversation(payload.conversation_id)
        if payload.conversation_id
        else service.create_conversation(title=payload.message[:80])
    )
    service.add_message(conversation.id, "user", payload.message)
    context = service.recent_context(conversation.id)
    chunks: list[str] = []
    request_id = uuid.uuid4()
    for chunk, _meta in llm.stream_chat(
        provider=provider,
        model=model,
        messages=context,
        conversation_id=conversation.id,
        temperature=payload.temperature,
        max_tokens=payload.max_tokens,
        request_id=request_id,
    ):
        chunks.append(chunk)
    message = "".join(chunks)
    service.add_message(conversation.id, "assistant", message, request_id=request_id)
    return ChatResponse(conversation_id=conversation.id, message=message, request_id=str(request_id))


@router.post("/stream")
def chat_stream(payload: ChatRequest, db: Session = Depends(get_db)):
    llm, provider, model = resolve_request(payload)
    service = ConversationService(db)
    conversation = (
        service.get_conversation(payload.conversation_id)
        if payload.conversation_id
        else service.create_conversation(title=payload.message[:80])
    )
    service.add_message(conversation.id, "user", payload.message)
    context = service.recent_context(conversation.id)
    request_id = uuid.uuid4()

    def conversation_cancelled() -> bool:
        with SessionLocal() as state_db:
            return ConversationService(state_db).get_conversation(conversation.id).status == "cancelled"

    def generate():
        chunks: list[str] = []
        yield sse(
            "conversation",
            {
                "conversation_id": str(conversation.id),
                "request_id": str(request_id),
                "provider": provider,
                "model": model,
            },
        )
        try:
            for chunk, _meta in llm.stream_chat(
                provider=provider,
                model=model,
                messages=context,
                conversation_id=conversation.id,
                temperature=payload.temperature,
                max_tokens=payload.max_tokens,
                request_id=request_id,
                is_cancelled=conversation_cancelled,
            ):
                chunks.append(chunk)
                yield sse("token", {"content": chunk, "request_id": str(request_id)})
            assistant_text = "".join(chunks)
            with SessionLocal() as write_db:
                ConversationService(write_db).add_message(
                    conversation.id, "assistant", assistant_text, request_id=request_id
                )
            yield sse(
                "done",
                {
                    "conversation_id": str(conversation.id),
                    "request_id": str(request_id),
                    "message": assistant_text,
                },
            )
        except InferenceCancelled:
            yield sse(
                "cancelled",
                {"conversation_id": str(conversation.id), "request_id": str(request_id)},
            )
        except Exception as exc:
            yield sse("error", {"message": str(exc), "request_id": str(request_id)})

    return StreamingResponse(generate(), media_type="text/event-stream")
