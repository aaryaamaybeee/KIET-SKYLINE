"""Orchestrator: the 'brain' that wires all agents together.
message -> (quiz answer shortcut | Router) -> entity extraction -> specialist agent -> audit log -> chat history."""
import re
import time

from . import db
from .agents.base import Result
from .agents.gamification import GamificationAgent
from .agents.logger import logger
from .agents.placement import PlacementAgent
from .agents.quiz import QuizAgent
from .agents.rag import RagAgent
from .agents.router import RouterAgent
from .agents.ticket import TicketAgent

ANSWER_RE = re.compile(r"^(?:option|answer|ans)?\s*[:\-]?\s*\(?([abcd])\)?\.?$")
TICKET_ID_RE = re.compile(r"(?:tkt|ticket)[-\s#]*0*(\d+)|#0*(\d+)", re.I)


class Orchestrator:
    def __init__(self):
        self.router = RouterAgent()
        self.rag = RagAgent()
        self.placement = PlacementAgent()
        self.ticket = TicketAgent()
        self.quiz = QuizAgent()
        self.game = GamificationAgent()
        self.agents = {
            "faq": self.rag, "placement_info": self.placement, "placement_apply": self.placement,
            "ticket_create": self.ticket, "ticket_status": self.ticket,
            "quiz": self.quiz, "quiz_answer": self.quiz,
            "leaderboard": self.game, "progress": self.game,
        }

    # ---------- helpers ----------
    @staticmethod
    def extract_entities(text: str) -> dict:
        ents: dict = {}
        t = text.lower()
        for j in db.query("SELECT * FROM jobs"):
            if re.search(r"\b" + re.escape(j["company"].lower()) + r"\b", t):
                ents["job"] = j
                break
        m = TICKET_ID_RE.search(text)
        if m:
            ents["ticket_id"] = int(m.group(1) or m.group(2))
        return ents

    @staticmethod
    def smalltalk(text: str) -> Result:
        t = text.lower()
        if re.search(r"thank|shukriya|dhanyavaad|bye", t):
            return Result("Khushi hui madad karke! Kuch aur chahiye toh bas poochiye 🙂")
        return Result("Namaste! Main KIET Skyline hoon. Aap mujhse fees, exams, hostel, placements ke baare me pooch sakte hain, "
                      "ticket raise kar sakte hain, ya quiz khel sakte hain.",
                      actions=[{"type": "show_suggestions", "items": ["Placement drives", "Raise a ticket", "Start a quiz", "Leaderboard"]}])

    # ---------- main entry ----------
    def chat(self, user: dict, message: str) -> dict:
        t0 = time.time()
        message = message.strip()[:1000]
        pending = user.get("pending_qid")
        if pending and ANSWER_RE.match(message.lower()):
            intent, conf = "quiz_answer", 1.0
        else:
            intent, conf = self.router.predict(message)
        agent = self.agents.get(intent)
        agent_name = agent.name if agent else "smalltalk"
        status = "ok"
        try:
            res = agent.handle(intent, user, message, self.extract_entities(message)) if agent else self.smalltalk(message)
        except Exception as e:  # never crash the chat
            status = "error"
            logger.log(user["id"], agent_name, intent, "error", 0, f"{type(e).__name__}: {e}")
            res = Result("Kuch gadbad ho gayi. Dobara try karein ya helpdesk ticket raise karein.", suggest_ticket=True)
        ms = int((time.time() - t0) * 1000)
        logger.log(user["id"], agent_name, intent, status, ms, message[:200])
        db.execute("INSERT INTO chat_history(user_id,role,message,intent,confidence) VALUES(?,?,?,?,?)",
                   (user["id"], "user", message, intent, conf))
        db.execute("INSERT INTO chat_history(user_id,role,message,intent,confidence) VALUES(?,?,?,?,?)",
                   (user["id"], "bot", res.reply, intent, conf))
        return {
            "reply": res.reply, "intent": intent, "confidence": conf, "agent": agent_name,
            "data": res.data, "actions": res.actions, "xp_awarded": res.xp,
            "new_badges": res.new_badges, "suggest_ticket": res.suggest_ticket, "latency_ms": ms,
        }
