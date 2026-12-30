"""Serves the built website and lets it call the API under /api (same port, no Node needed)."""
from pathlib import Path

from fastapi.staticfiles import StaticFiles

DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"


class StripApiPrefix:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"].startswith("/api/"):
            scope = dict(scope, path=scope["path"][4:], raw_path=scope["path"][4:].encode())
        await self.app(scope, receive, send)


def setup_web(app):
    app.add_middleware(StripApiPrefix)
    if DIST.is_dir():
        app.mount("/", StaticFiles(directory=DIST, html=True), name="web")
