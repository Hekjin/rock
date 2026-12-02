# API Specification (CampusBreak / QuizAI)

## Health
| Method & Path | Roles | Description |
|---|---|---|
| `GET /api/health` | all | `200`, DB status |

## Auth (Modules 1–2)
| Method & Path | Roles | Description |
|---|---|---|
| `POST /api/auth/register` | all | `201` (no password in response; `409` duplicate email; `422` invalid role/short password) |
| `POST /api/auth/login` | all | `200` or `401` |

## Users (Module 3)
| Method & Path | Roles | Description |
|---|---|---|
| `GET /api/users` | `admin` | `200` list (`403` for teacher/student) |
| `GET /api/users/{id}` | `admin` | `200` or `404` |
| `PATCH /api/users/{id}` | `admin` | `200` update name/role (`400` on self role change) |
| `DELETE /api/users/{id}` | `admin` | `204` (`400` on self delete) |

## Quizzes, Questions & Attempts (Modules 4–6)
| Method & Path | Roles | Description |
|---|---|---|
| `GET /api/quizzes` | all | `200` (student: published; teacher: own + published; admin: all) |
| `POST /api/quizzes` | `teacher`, `admin` | `201` create draft quiz |
| `GET /api/quizzes/{id}` | all | `200` or `404` (`is_correct` hidden for students) |
| `PATCH /api/quizzes/{id}` | `teacher`, `admin` | `200` (`403` if foreign quiz) |
| `DELETE /api/quizzes/{id}` | `teacher`, `admin` | `204` (`403` if foreign quiz) |
| `POST /api/quizzes/{id}/questions` | `teacher`, `admin` | `201` (`400` if published or invalid `correct_index`) |
| `PATCH /api/questions/{id}` | `teacher`, `admin` | `200` (`400` if published; `403` if foreign) |
| `DELETE /api/questions/{id}` | `teacher`, `admin` | `204` (`400` if published; `403` if foreign) |
| `POST /api/quizzes/{id}/publish` | `teacher`, `admin` | `200` (`400` if quiz has no questions) |
| `POST /api/quizzes/{id}/attempts` | `student` | `201` submit answers (`400` on answer count mismatch) |
| `GET /api/attempts/me` | `student` | `200` list current student's attempts |

## AI Question Generation (Lesson 14)
| Method & Path | Roles | Description |
|---|---|---|
| `POST /api/ai/generate-questions` | `teacher`, `admin` | `200` returns `GenerateResponse` (`source: ai \| fallback`, `warning`), does not write to DB; `403` for `student`; `422` if `text` < 50 chars or `count` out of `1..10` |
