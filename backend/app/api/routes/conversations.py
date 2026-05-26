from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.conversation import ConversationCreate, ConversationDetail, ConversationRead
from app.services.conversation_service import ConversationService

router = APIRouter(prefix="/conversations", tags=["conversations"])


@router.post("", response_model=ConversationRead)
def create_conversation(payload: ConversationCreate, db: Session = Depends(get_db)):
    return ConversationService(db).create_conversation(payload.title)


@router.get("", response_model=list[ConversationRead])
def list_conversations(db: Session = Depends(get_db)):
    return ConversationService(db).list_conversations()


@router.get("/{conversation_id}", response_model=ConversationDetail)
def get_conversation(conversation_id: UUID, db: Session = Depends(get_db)):
    service = ConversationService(db)
    conversation = service.get_conversation(conversation_id)
    return {
        "id": conversation.id,
        "title": conversation.title,
        "status": conversation.status,
        "created_at": conversation.created_at,
        "updated_at": conversation.updated_at,
        "messages": service.get_conversation_messages(conversation_id),
    }


@router.post("/{conversation_id}/cancel", response_model=ConversationRead)
def cancel_conversation(conversation_id: UUID, db: Session = Depends(get_db)):
    return ConversationService(db).cancel_conversation(conversation_id)
