# Agent Specifications

SAGE is the master orchestrator. Personas are defined in `app/agents/personas.py` (role, colour, block, welcome message, quick actions, documents, intents).

| Persona | Block | Handles |
|---|---|---|
| ADMIRA | Admissions Office | admissions, fees_scholarships, kiet_official documents |
| ACADEMIX | Academic Affairs | exams, attendance policy documents; academic calendar |
| PLEASement | Placement Tower | drives, eligibility, applications, statistics |
| CAMPUSIA | Campus Hub | hostel, campus life documents; building directions |
| EVENTRA | Events Hall | events, registrations |
| LIBRIA | Library | library information and rules |
| GRIEVIA | Helpdesk Tower | tickets, human handoff |
| SCHOLARA | Academics / Finance Tower | own attendance, marks, timetable, fees, profile |
| FACULTIQ | Faculty Hub | faculty assignments |

Rules for every agent: answer only from supplied data or documents; never invent KIET facts; label synthetic data; respect role permissions.
Admins can edit each persona's prompt, see all versions, roll back, or disable it (`/admin/agents`).
