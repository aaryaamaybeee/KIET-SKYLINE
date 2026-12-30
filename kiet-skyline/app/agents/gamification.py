"""Gamification agent: XP, levels, badges, leaderboard. Other agents call reward() after useful actions."""
from .. import db
from .base import Agent, Result


def level_for(xp: int) -> int:
    return xp // 100 + 1


def check_badges(user_id: int) -> list:
    """Award any newly-earned badges; return list of {code,name}."""
    have = {r["code"] for r in db.query("SELECT code FROM user_badges WHERE user_id=?", (user_id,))}
    u = db.query("SELECT xp FROM users WHERE id=?", (user_id,), one=True) or {"xp": 0}
    cnt = lambda sql: db.query(sql, (user_id,), one=True)["c"]  # noqa: E731
    last5 = db.query("SELECT correct FROM attempts WHERE user_id=? ORDER BY id DESC LIMIT 5", (user_id,))
    earned = {
        "first_blood": cnt("SELECT COUNT(*) c FROM attempts WHERE user_id=? AND correct=1") >= 1,
        "streak_5": len(last5) == 5 and all(r["correct"] for r in last5),
        "placement_ready": cnt("SELECT COUNT(*) c FROM applications WHERE user_id=?") >= 1,
        "voice_raised": cnt("SELECT COUNT(*) c FROM tickets WHERE user_id=?") >= 1,
        "curious_mind": cnt("SELECT COUNT(*) c FROM chat_history WHERE user_id=? AND role='user'") >= 10,
        "level_5": level_for(u["xp"]) >= 5,
    }
    new = []
    for code, ok in earned.items():
        if ok and code not in have:
            db.execute("INSERT OR IGNORE INTO user_badges(user_id,code) VALUES(?,?)", (user_id, code))
            b = db.query("SELECT code,name FROM badges WHERE code=?", (code,), one=True)
            if b:
                new.append(b)
    return new


def reward(user_id: int, xp: int, reason: str = "") -> tuple[int, list]:
    if xp:
        db.execute("UPDATE users SET xp = xp + ? WHERE id=?", (xp, user_id))
    return xp, check_badges(user_id)


def leaderboard(limit: int = 10) -> list:
    rows = db.query(
        "SELECT id, name, branch, year, xp FROM users WHERE role='student' ORDER BY xp DESC, id ASC LIMIT ?", (limit,)
    )
    for i, r in enumerate(rows, 1):
        r["rank"], r["level"] = i, level_for(r["xp"])
    return rows


def rank_of(user_id: int) -> int:
    u = db.query("SELECT xp FROM users WHERE id=?", (user_id,), one=True)
    return db.query("SELECT COUNT(*)+1 r FROM users WHERE role='student' AND xp > ?", (u["xp"],), one=True)["r"]


def progress(user_id: int) -> dict:
    u = db.query("SELECT id,name,xp FROM users WHERE id=?", (user_id,), one=True)
    badges = db.query(
        "SELECT b.code,b.name,b.description,ub.earned_at FROM user_badges ub JOIN badges b ON b.code=ub.code WHERE ub.user_id=?",
        (user_id,),
    )
    lvl = level_for(u["xp"])
    return {"xp": u["xp"], "level": lvl, "xp_to_next_level": lvl * 100 - u["xp"], "rank": rank_of(user_id), "badges": badges}


class GamificationAgent(Agent):
    name = "gamification"

    def handle(self, intent, user, text, entities) -> Result:
        if intent == "leaderboard":
            top = leaderboard(5)
            lines = [f"{r['rank']}. {r['name']} — {r['xp']} XP (Lv {r['level']})" for r in top]
            me = rank_of(user["id"])
            return Result(f"Top students:\n" + "\n".join(lines) + f"\nAapki rank: #{me}", {"leaderboard": top, "my_rank": me},
                          [{"type": "show_leaderboard"}])
        p = progress(user["id"])
        names = ", ".join(b["name"] for b in p["badges"]) or "abhi koi nahi"
        return Result(
            f"Level {p['level']} | {p['xp']} XP | Rank #{p['rank']}. Next level me {p['xp_to_next_level']} XP baaki. Badges: {names}.",
            p, [{"type": "show_profile"}],
        )
