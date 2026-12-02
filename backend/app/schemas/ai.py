from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.question import QuestionCreate


class GenerateRequest(BaseModel):
    """Мұғалім мәтін береді — AI сол мәтін бойынша тест сұрақтарын ұсынады."""

    text: str = Field(min_length=50, max_length=6000)
    count: int = Field(default=3, ge=1, le=10)
    language: Literal["kk", "ru", "en"] = "kk"


class GeneratedQuestions(BaseModel):
    """LLM-нің JSON жауабы дәл осы схемаға сай болуы керек — әйтпесе қабылдамаймыз."""

    questions: list[QuestionCreate]


class GenerateResponse(BaseModel):
    source: Literal["ai", "fallback"]
    model: str | None = None
    questions: list[QuestionCreate]
    warning: str | None = None
