from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.profile import StudentProfile
from app.services.ai_service import generate_ai_response
from app.services.copilot_service import generate_copilot_reply

router = APIRouter(
    prefix="/api/ai",
    tags=["AI Assistant"]
)


class AITestRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=2000)


class CopilotMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class CopilotChatRequest(BaseModel):
    profile_id: Optional[int] = None
    message: str = Field(min_length=2, max_length=2000)
    history: list[CopilotMessage] = Field(default_factory=list, max_length=12)

    @field_validator("message")
    @classmethod
    def strip_message(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Please enter a message of at least 2 characters.")
        return cleaned


@router.post("/test")
def test_ai(request: AITestRequest):
    try:
        result = generate_ai_response(request.prompt)

        return {
            "status": "success",
            "model_response": result
        }

    except RuntimeError as error:
        raise HTTPException(
            status_code=503,
            detail=str(error),
        )
    except Exception:
        raise HTTPException(
            status_code=502,
            detail="AI provider request failed. Please try again later.",
        )


@router.post("/copilot/chat")
def copilot_chat(
    request: CopilotChatRequest,
    db: Session = Depends(get_db),
):
    student = None
    if request.profile_id is not None:
        student = (
            db.query(StudentProfile)
            .filter(StudentProfile.id == request.profile_id)
            .first()
        )
        if not student:
            raise HTTPException(
                status_code=404,
                detail="Student profile not found.",
            )

    try:
        history_payload = [msg.model_dump() for msg in request.history]
        return generate_copilot_reply(
            student=student,
            message=request.message,
            history=history_payload,
            db=db,
        )
    except RuntimeError as error:
        raise HTTPException(
            status_code=503,
            detail=str(error),
        )
    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Unable to generate a Copilot response right now. Please try again.",
        )
