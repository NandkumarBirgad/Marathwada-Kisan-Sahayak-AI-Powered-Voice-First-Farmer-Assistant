from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from models.core import ChatMessage
from services.rag import answer_question

router = APIRouter(tags=["chat"])


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=1000)
    crop: str | None = Field(default=None, description="e.g. soyabean, kapus, tur")
    district: str | None = Field(default=None, description="e.g. Latur, Jalna")
    user_id: int | None = Field(default=None)


class SourceItem(BaseModel):
    title: str
    source_org: str
    page: int | None
    similarity: float


class ChatResponse(BaseModel):
    message_id: int
    answer: str
    sources: list[SourceItem]
    disclaimer: str | None = None
    blocked: bool = False
    intent: str | None = None
    latency_ms: int | None = None


def get_recent_history(
    db: Session,
    crop: str | None = None,
    user_id: int | None = None,
    limit: int = 4,
) -> list[dict]:
    stmt = select(ChatMessage).order_by(ChatMessage.id.desc()).limit(limit)
    if user_id is not None:
        stmt = stmt.where(ChatMessage.user_id == user_id)
    elif crop is not None:
        stmt = stmt.where(ChatMessage.crop == crop)
    rows = list(reversed(db.execute(stmt).scalars().all()))
    return [{"role": r.role, "text": r.text} for r in rows]


def save_chat_pair(
    db: Session,
    question: str,
    result: dict,
    crop: str | None = None,
    district: str | None = None,
    user_id: int | None = None,
) -> int:
    user_msg = ChatMessage(
        user_id=user_id,
        role="user",
        text=question,
        crop=crop,
        district=district,
        intent=result.get("intent"),
    )
    assistant_msg = ChatMessage(
        user_id=user_id,
        role="assistant",
        text=result["answer"],
        crop=crop,
        district=district,
        sources=result["sources"],
        intent=result.get("intent"),
        latency_ms=result.get("latency_ms"),
        blocked=result["blocked"],
    )
    db.add_all([user_msg, assistant_msg])
    db.commit()
    db.refresh(assistant_msg)
    return assistant_msg.id


@router.post("/chat", response_model=ChatResponse)
def chat_endpoint(payload: ChatRequest, db: Session = Depends(get_db)):
    history = get_recent_history(db, crop=payload.crop, user_id=payload.user_id, limit=4)
    result = answer_question(
        db=db,
        question=payload.question,
        crop=payload.crop,
        district=payload.district,
        chat_history=history,
    )
    message_id = save_chat_pair(
        db=db,
        question=payload.question,
        result=result,
        crop=payload.crop,
        district=payload.district,
        user_id=payload.user_id,
    )
    return ChatResponse(message_id=message_id, **result)
