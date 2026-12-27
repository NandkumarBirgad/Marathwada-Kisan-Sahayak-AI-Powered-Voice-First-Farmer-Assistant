from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from models.core import ChatMessage

router = APIRouter(tags=["feedback"])


class FeedbackRequest(BaseModel):
    message_id: int
    feedback: Literal[1, -1] = Field(..., description="1 = helpful (thumbs up), -1 = incorrect (thumbs down)")
    reason: str | None = Field(default=None, max_length=255)


class FeedbackResponse(BaseModel):
    message_id: int
    feedback: int
    reason: str | None = None


@router.post("/feedback", response_model=FeedbackResponse)
def submit_feedback(payload: FeedbackRequest, db: Session = Depends(get_db)):
    msg = db.get(ChatMessage, payload.message_id)
    if not msg or msg.role != "assistant":
        raise HTTPException(status_code=404, detail="Assistant message not found.")

    msg.feedback = payload.feedback
    msg.feedback_reason = payload.reason
    db.commit()
    return FeedbackResponse(message_id=msg.id, feedback=msg.feedback, reason=msg.feedback_reason)


@router.get("/feedback/flagged")
def list_flagged_messages(db: Session = Depends(get_db)):
    stmt = (
        select(ChatMessage)
        .where((ChatMessage.feedback == -1) | (ChatMessage.blocked.is_(True)))
        .order_by(ChatMessage.created_at.desc())
        .limit(50)
    )
    rows = db.execute(stmt).scalars().all()
    return [
        {
            "id": r.id,
            "text": r.text,
            "crop": r.crop,
            "district": r.district,
            "blocked": r.blocked,
            "feedback": r.feedback,
            "feedback_reason": r.feedback_reason,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
