"""Audit / Logging agent: every agent call and every credential event lands in audit_log."""
import re

from .. import db

_SECRET = re.compile(r"(password|passwd|pwd|token|secret)\s*[:=]\s*\S+", re.I)


def redact(text: str) -> str:
    return _SECRET.sub(r"\1=[REDACTED]", text or "")


class AuditLogger:
    name = "logger"

    def log(self, user_id, agent: str, action: str, status: str = "ok", latency_ms: int = 0, detail: str = "") -> None:
        try:
            db.execute(
                "INSERT INTO audit_log(user_id,agent,action,status,latency_ms,detail) VALUES(?,?,?,?,?,?)",
                (user_id, agent, action, status, int(latency_ms), redact(detail)[:500]),
            )
        except Exception:
            pass  # logging must never break a request

    def recent(self, limit: int = 100, agent: str | None = None, user_id: int | None = None) -> list:
        sql, args = "SELECT * FROM audit_log WHERE 1=1", []
        if agent:
            sql += " AND agent=?"
            args.append(agent)
        if user_id:
            sql += " AND user_id=?"
            args.append(user_id)
        sql += " ORDER BY id DESC LIMIT ?"
        args.append(min(max(limit, 1), 500))
        return db.query(sql, tuple(args))

    def stats(self) -> dict:
        per_agent = db.query(
            "SELECT agent, COUNT(*) calls, ROUND(AVG(latency_ms),1) avg_ms, "
            "SUM(CASE WHEN status!='ok' THEN 1 ELSE 0 END) errors FROM audit_log GROUP BY agent ORDER BY calls DESC"
        )
        return {"per_agent": per_agent, "total": sum(r["calls"] for r in per_agent)}


logger = AuditLogger()
