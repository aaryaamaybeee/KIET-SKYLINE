"""Analytics Agent: admin dashboard insights + knowledge-base gaps (questions the bot could not answer)."""
from ..db import query, query_one


def summary(days: int = 14) -> dict:
    since = f"datetime('now','-{int(days)} days')"
    tot = query_one(f"""SELECT COUNT(*) AS n, COUNT(DISTINCT session_id) AS sessions, COUNT(DISTINCT user_id) AS users,
                        ROUND(AVG(confidence),3) AS avg_conf, ROUND(AVG(latency_ms),0) AS avg_latency,
                        SUM(escalated) AS escalated FROM chat_logs WHERE created_at >= {since}""")
    n = tot["n"] or 0
    fb = query_one(f"SELECT SUM(feedback=1) AS up, SUM(feedback=-1) AS down FROM chat_logs WHERE feedback IS NOT NULL AND created_at >= {since}")
    return {
        "window_days": days,
        "totals": {**tot, "escalation_rate": round(100 * (tot["escalated"] or 0) / n, 1) if n else 0,
                   "self_service_rate": round(100 - 100 * (tot["escalated"] or 0) / n, 1) if n else 0},
        "feedback": {"thumbs_up": fb["up"] or 0, "thumbs_down": fb["down"] or 0},
        "by_intent": query(f"SELECT intent, COUNT(*) AS n, ROUND(AVG(confidence),2) AS avg_conf FROM chat_logs WHERE created_at >= {since} GROUP BY intent ORDER BY n DESC"),
        "by_agent": query(f"SELECT agent, COUNT(*) AS n FROM chat_logs WHERE created_at >= {since} GROUP BY agent ORDER BY n DESC"),
        "daily": query(f"SELECT substr(created_at,1,10) AS day, COUNT(*) AS n FROM chat_logs WHERE created_at >= {since} GROUP BY day ORDER BY day"),
        "knowledge_gaps": query(f"""SELECT user_text, ROUND(confidence,2) AS confidence, created_at FROM chat_logs
                                    WHERE agent='knowledge' AND confidence < 0.35 AND created_at >= {since} AND synthetic=0
                                    ORDER BY id DESC LIMIT 15"""),
        "tickets": {
            "by_status": query("SELECT status, COUNT(*) AS n FROM tickets GROUP BY status"),
            "by_department": query("SELECT department, COUNT(*) AS n FROM tickets GROUP BY department ORDER BY n DESC"),
            "by_priority": query("SELECT priority, COUNT(*) AS n FROM tickets GROUP BY priority"),
            "sla_breached_open": query_one("SELECT COUNT(*) AS n FROM tickets WHERE status IN ('open','in_progress','waiting_user') AND sla_due < datetime('now')")["n"],
        },
        "placements": query("""SELECT d.company, COUNT(a.id) AS applications FROM drives d LEFT JOIN applications a ON a.drive_id=d.id
                               GROUP BY d.id ORDER BY applications DESC LIMIT 10"""),
    }
