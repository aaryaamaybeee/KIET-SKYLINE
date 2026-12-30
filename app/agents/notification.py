"""Notification Agent: in-app notifications (for the frontend bell icon / tower window glow)."""
from ..db import execute, query, utcnow


def notify(user_id: int, text: str, kind: str = "info") -> None:
    execute("INSERT INTO notifications(user_id,text,kind,is_read,created_at) VALUES(?,?,?,0,?)",
            (user_id, text, kind, utcnow()))


def list_for(user_id: int, unread_only: bool = False) -> list[dict]:
    sql = "SELECT * FROM notifications WHERE user_id=?"
    if unread_only:
        sql += " AND is_read=0"
    return query(sql + " ORDER BY id DESC LIMIT 50", (user_id,))


def mark_read(user_id: int, notif_id: int | None = None) -> None:
    if notif_id:
        execute("UPDATE notifications SET is_read=1 WHERE user_id=? AND id=?", (user_id, notif_id))
    else:
        execute("UPDATE notifications SET is_read=1 WHERE user_id=?", (user_id,))


def notify_eligible_students(drive: dict) -> int:
    """Nayi drive aane par saare eligible students ko notification."""
    from .placement import check_eligibility
    count = 0
    for s in query("SELECT s.*, u.id AS uid FROM students s JOIN users u ON u.student_id=s.id"):
        ok, _ = check_eligibility(s, drive)
        if ok:
            notify(s["uid"], f"New drive: {drive['company']} ({drive['role']}, {drive['ctc_lpa']} LPA). Last date {drive['last_date']}.", "placement")
            count += 1
    return count
