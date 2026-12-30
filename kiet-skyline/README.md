# KIET Skyline

Campus guide website with a chat assistant (SAGE), 2D/3D campus map and student, faculty and admin portals.
Demo data is synthetic, not official KIET records.

## Run (Windows)
1. Install Python 3.10 or newer (tick "Add Python to PATH").
2. Double-click `start_windows.bat`. The first run needs internet and takes a few minutes.
3. The site opens at http://localhost:8000 (refresh if it opens before the server is ready).

Mac/Linux: `pip install -r requirements.txt && python -m uvicorn app.main:app`

## Demo logins (password `Demo@123`)
`student@demo.edu`, `faculty@demo.edu`, `admin@demo.edu`

## Folders
| Folder | What is in it |
|---|---|
| `app/` | FastAPI backend and chat agents |
| `data/` | Database (`skyline.db`, created automatically), seed scripts and knowledge-base documents |
| `frontend/` | React website; `dist/` is the built copy the backend serves |
| `ml/` | Intent model and training scripts |
| `tests/` | Backend tests: `python -m pytest -q` |

## Good to know
- Reset the database: stop the server, delete `data/skyline.db`, start again.
- After editing the website (needs Node 18+): `cd frontend && npm install && npm run build`
- Students and faculty are signed out after 5 minutes without activity.
- Voice typing needs Chrome or Edge, microphone permission and internet.
- Before any real deployment set `JWT_SECRET` and change the demo passwords.
