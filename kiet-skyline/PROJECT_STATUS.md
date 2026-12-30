# Project Status

| Area | Status |
|---|---|
| Backend (FastAPI, SQLite, RBAC, audit) | Done, 90 automated tests passing |
| SAGE orchestrator + supervisor verification | Done, routing eval 60/60 |
| Nine personas (ADMIRA, ACADEMIX, PLEASement, CAMPUSIA, EVENTRA, LIBRIA, GRIEVIA, SCHOLARA, FACULTIQ) | Done as configurable personas over shared agents |
| Events, academic calendar, buildings | Done (synthetic data) |
| Admin prompt editor with versions and rollback | Done (API); prompt is used as the LLM system prompt when an LLM is enabled |
| Rate limiting (chat 30/min, login 10/min) | Done (in-memory, single process) |
| English + Hinglish | Done (localizer) |
| Frontend 2D animated city, portals, chat, workflow player | Done |
| Frontend 3D campus (React Three Fiber) | See frontend/README.md |

## Known limits
- All campus buildings, events and calendar entries are SYNTHETIC placeholders. The official KIET presentation/data was not provided.
- The rate limiter is per process; use a gateway or Redis in production.
- Personas share one model and one RAG index; they are not separate services.
