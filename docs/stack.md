# Technology Stack (CampusBreak / QuizAI)

- **Backend:** FastAPI, Pydantic v2, Python 3.13
- **Database:** PostgreSQL, SQLAlchemy 2, Alembic
- **Auth:** Keycloak (OIDC / RS256 JWKS via PyJWT)
- **Frontend:** Next.js 16
- **Testing & Linting:** pytest, ruff
- **LLM Client:** `urllib.request` → Ollama `/api/generate` (без сторонних библиотек, настройка через `.env`)
- **AI Prompting & Validation:** `PROMPT_VERSION = "v1"`, изоляция текста в `<<< >>>`, строгая проверка ответа через `GeneratedQuestions.model_validate_json`
- **AI Resilience:** автоматический rule-based fallback при `LLMError` / `ValidationError` (`source: "fallback"` + `warning`)
