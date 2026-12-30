"""Audit / Logging Agent: security events + a record of every chat turn."""
import json

from ..db import execute, query, utcnow


def log(action: str, user_id: int | None = None, detail: str | dict = "", ip: str = "") -> None:
    if isinstance(detail, dict):
        detail = json.dumps(detail, ensure_ascii=False)
    execute("INSERT INTO audit_logs(ts,user_id,action,detail,ip) VALUES(?,?,?,?,?)",
            (utcnow(), user_id, action, str(detail)[:1000], ip))


def log_chat(session_id, user_id, user_text, bot_reply, intent, confidence, agent, latency_ms, escalated, flags) -> int:
    return execute(
        """INSERT INTO chat_logs(session_id,user_id,user_text,bot_reply,intent,confidence,agent,latency_ms,escalated,flags,created_at)
           VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
        (session_id, user_id, user_text, bot_reply[:2000], intent, round(confidence, 3), agent, latency_ms,
         1 if escalated else 0, ",".join(flags), utcnow()),
    )


def recent_logs(limit: int = 100, action: str | None = None, user_id: int | None = None) -> list[dict]:
    sql, args = "SELECT * FROM audit_logs WHERE 1=1", []
    if action:
        sql += " AND action=?"
        args.append(action)
    if user_id:
        sql += " AND user_id=?"
        args.append(user_id)
    sql += " ORDER BY id DESC LIMIT ?"
    args.append(min(limit, 500))
    return query(sql, tuple(args))
