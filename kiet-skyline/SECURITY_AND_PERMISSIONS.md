# Security and Permissions

| Role | Access |
|---|---|
| visitor | public FAQs, events, calendar, buildings |
| student | read-only own records; event registration; own tickets and applications |
| faculty | read/write students only inside assigned department/year/subject; uploads; no fees, users or roles |
| admin | read/write students and faculty, fees, assignments, files, knowledge base, events, calendar, buildings, agent prompts |

Enforced on the backend for every request. Passwords use PBKDF2; JWT auth; guardrail masks PII and blocks prompt injection; uploads checked by magic bytes and size;
all writes are audit-logged; rate limits on chat and login; no API keys in the frontend; private records are never sent to an external LLM.
