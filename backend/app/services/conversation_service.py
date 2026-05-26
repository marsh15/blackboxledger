from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.conversation import Conversation
from app.models.inference_log import InferenceLog
from app.models.message import Message
from app.services.tokens import estimate_tokens


class ConversationService:
    def __init__(self, db: Session):
        self.db = db
        self.settings = get_settings()

    def create_conversation(self, title: str | None = None) -> Conversation:
        conversation = Conversation(title=title or "New conversation")
        self.db.add(conversation)
        self.db.commit()
        self.db.refresh(conversation)
        return conversation

    def list_conversations(self) -> list[Conversation]:
        return list(
            self.db.scalars(select(Conversation).order_by(desc(Conversation.updated_at))).all()
        )

    def get_conversation(self, conversation_id: UUID) -> Conversation:
        conversation = self.db.get(Conversation, conversation_id)
        if not conversation:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
        return conversation

    def get_conversation_messages(self, conversation_id: UUID) -> list[dict]:
        self.get_conversation(conversation_id)
        rows = self.db.execute(
            select(Message, InferenceLog)
                .outerjoin(InferenceLog, Message.request_id == InferenceLog.request_id)
                .where(Message.conversation_id == conversation_id)
                .order_by(Message.created_at)
        ).all()
        return [
            {
                "id": message.id,
                "conversation_id": message.conversation_id,
                "role": message.role,
                "content": message.content,
                "token_count": message.token_count,
                "request_id": message.request_id,
                "status": log.status if log else None,
                "total_tokens": log.total_tokens if log else None,
                "latency_ms": log.latency_ms if log else None,
                "provider": log.provider if log else None,
                "model": log.model if log else None,
                "created_at": message.created_at,
            }
            for message, log in rows
        ]

    def cancel_conversation(self, conversation_id: UUID) -> Conversation:
        conversation = self.get_conversation(conversation_id)
        conversation.status = "cancelled"
        self.db.add(conversation)
        self.db.commit()
        self.db.refresh(conversation)
        return conversation

    def add_message(
        self, conversation_id: UUID, role: str, content: str, request_id: UUID | None = None
    ) -> Message:
        conversation = self.get_conversation(conversation_id)
        if conversation.status != "active":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot add messages to a non-active conversation",
            )
        message = Message(
            conversation_id=conversation_id,
            role=role,
            content=content,
            token_count=estimate_tokens(content),
            request_id=request_id if role == "assistant" else None,
        )
        conversation.updated_at = datetime.now(timezone.utc)
        self.db.add(message)
        self.db.add(conversation)
        self.db.commit()
        self.db.refresh(message)
        return message

    def recent_context(self, conversation_id: UUID) -> list[dict[str, str]]:
        messages = list(
            self.db.scalars(
                select(Message)
                .where(Message.conversation_id == conversation_id)
                .order_by(desc(Message.created_at))
                .limit(self.settings.max_context_messages)
            ).all()
        )
        return [
            {"role": message.role, "content": message.content}
            for message in reversed(messages)
            if message.role in {"system", "user", "assistant"}
        ]
