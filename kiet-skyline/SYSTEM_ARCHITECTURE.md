# System Architecture

Browser (React) -> /api (proxy) -> FastAPI.

Chat pipeline: Guardrail -> Normalizer (case, typos, Hinglish) -> Router (classifier top-3 + entities) -> SAGE Supervisor
(score = 0.45 classifier + 0.30 rules + 0.15 context + 0.10 probe; safety override; output verification; fallback hops; clarification)
-> specialist agent -> Escalation -> output scrub -> Localizer -> Audit.

The response includes `workflow` events (received, corrected, classified, zoom, clarify, transfer, process, verify, escalated, answer, blocked, logged),
`routing`, `persona` and `ui {tower, window}`. The frontend decides how to animate them; the backend never depends on the renderer.

Storage: SQLite. Knowledge: markdown files in data/kb indexed by hybrid word+char TF-IDF.
