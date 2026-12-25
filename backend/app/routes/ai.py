
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services.ai_service import generate_ai_response

router = APIRouter(
    prefix="/api/ai",
    tags=["AI Assistant"]
)


class AITestRequest(BaseModel):
    prompt: str


@router.post("/test")
def test_ai(request: AITestRequest):
    try:
        result = generate_ai_response(request.prompt)

        return {
            "status": "success",
            "model_response": result
        }

    except Exception as error:
        raise HTTPException(
            status_code=502,
            detail=f"AI provider request failed: {str(error)}"
        )
