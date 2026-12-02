from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.deps import get_ai_service, require_role
from app.models.user import User
from app.schemas.ai import GenerateRequest, GenerateResponse
from app.services.ai_service import AIService

router = APIRouter(prefix="/api/ai", tags=["ai"])

TeacherOrAdmin = Annotated[User, Depends(require_role("teacher", "admin"))]


@router.post(
    "/generate-questions",
    response_model=GenerateResponse,
    status_code=status.HTTP_200_OK,
)
def generate_quiz_questions(
    data: GenerateRequest,
    _current_user: TeacherOrAdmin,
    service: Annotated[AIService, Depends(get_ai_service)],
) -> GenerateResponse:
    return service.generate_questions(data)
