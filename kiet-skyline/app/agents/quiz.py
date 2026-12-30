"""Quiz / Question agent: serves MCQs, evaluates answers, awards XP (first correct attempt only)."""
import json
import re

from .. import db
from . import gamification
from .base import Agent, Result

XP = {"easy": 5, "medium": 10, "hard": 15}
TOPIC_WORDS = {
    "aptitude": r"aptitude|math|reasoning|quant",
    "dsa": r"\bdsa\b|data structure|algorithm|coding",
    "dbms": r"dbms|sql|database",
    "os": r"\bos\b|operating system",
    "verbal": r"verbal|english|grammar|vocab",
    "programming": r"python|programming",
    "networks": r"network|\bcn\b",
    "campus": r"campus|college rule",
}


def detect_topic(text: str) -> str | None:
    t = text.lower()
    for topic, pat in TOPIC_WORDS.items():
        if re.search(pat, t):
            return topic
    return None


def _public(q: dict) -> dict:
    return {"id": q["id"], "topic": q["topic"], "difficulty": q["difficulty"], "question": q["question"],
            "options": json.loads(q["options"])}


def next_question(user_id: int, topic: str | None = None, difficulty: str | None = None) -> dict | None:
    sql = "SELECT * FROM questions WHERE id NOT IN (SELECT question_id FROM attempts WHERE user_id=? AND correct=1)"
    args: list = [user_id]
    if topic:
        sql += " AND topic=?"
        args.append(topic)
    if difficulty:
        sql += " AND difficulty=?"
        args.append(difficulty)
    q = db.query(sql + " ORDER BY RANDOM() LIMIT 1", tuple(args), one=True)
    if q:
        db.execute("UPDATE users SET pending_qid=? WHERE id=?", (q["id"], user_id))
        return _public(q)
    return None


def topics() -> list[dict]:
    return db.query("SELECT topic, COUNT(*) questions FROM questions GROUP BY topic ORDER BY topic")


def submit(user_id: int, question_id: int, chosen: int) -> dict | None:
    q = db.query("SELECT * FROM questions WHERE id=?", (question_id,), one=True)
    if not q:
        return None
    opts = json.loads(q["options"])
    if not 0 <= chosen < len(opts):
        raise ValueError("chosen option out of range")
    correct = chosen == q["answer"]
    already = db.query("SELECT id FROM attempts WHERE user_id=? AND question_id=? AND correct=1", (user_id, question_id), one=True)
    xp = XP.get(q["difficulty"], 5) if correct and not already else 0
    db.execute("INSERT INTO attempts(user_id,question_id,chosen,correct,xp) VALUES(?,?,?,?,?)",
               (user_id, question_id, chosen, int(correct), xp))
    db.execute("UPDATE users SET pending_qid=NULL WHERE id=? AND pending_qid=?", (user_id, question_id))
    xp, badges = gamification.reward(user_id, xp, "quiz")
    return {"correct": correct, "correct_option": q["answer"], "explanation": q["explanation"], "xp": xp, "new_badges": badges}


def stats(user_id: int) -> dict:
    return db.query(
        "SELECT COUNT(*) attempted, COALESCE(SUM(correct),0) correct, COALESCE(SUM(xp),0) xp_earned FROM attempts WHERE user_id=?",
        (user_id,), one=True)


class QuizAgent(Agent):
    name = "quiz"
    LETTERS = "ABCD"

    def handle(self, intent, user, text, entities) -> Result:
        if intent == "quiz_answer":
            pending = user.get("pending_qid")
            m = re.search(r"([a-d])", text.lower())
            r = submit(user["id"], pending, self.LETTERS.lower().index(m.group(1)))
            right = self.LETTERS[r["correct_option"]]
            head = "Sahi jawab! 🎉" if r["correct"] else f"Galat — sahi jawab {right} hai."
            return Result(f"{head} {r['explanation']} (+{r['xp']} XP)", r, [{"type": "quiz_result"}], xp=r["xp"], new_badges=r["new_badges"])
        q = next_question(user["id"], detect_topic(text))
        if not q:
            return Result("Is topic ke saare questions aap solve kar chuke hain! Koi aur topic try karein.", {"topics": topics()})
        body = "\n".join(f"{self.LETTERS[i]}) {o}" for i, o in enumerate(q["options"]))
        return Result(f"[{q['topic']} · {q['difficulty']}] {q['question']}\n{body}\nA/B/C/D me jawab bhejein.",
                      {"question": q}, [{"type": "show_quiz"}])
