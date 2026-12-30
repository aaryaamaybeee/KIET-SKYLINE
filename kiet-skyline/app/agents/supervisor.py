"""Supervisor (Linking) Agent.
The router does not trust a single classifier. The Supervisor cross-verifies 4 INDEPENDENT signals and builds a ranked list
of candidate agents, then verifies the agent output as well; if it is wrong or weak, the query is transferred to the next agent.

Signals:
  1. ML classifier probability          (ml/intent.pkl)
  2. Lexical rule evidence              (regex weights per intent)
  3. Context fit                        (personal markers such as 'my', login state, entities found)
  4. Knowledge probe                    (RAG similarity: do the documents contain an answer?)
Final score = 0.45*clf + 0.30*rule + 0.15*context + 0.10*probe(for knowledge)
Safety overrides (ragging/harassment/self-harm) take top priority."""
import re
from dataclasses import dataclass, field

from .. import llm
from ..config import settings
from .base import Ctx, Result
from .knowledge import knowledge_agent

PERSONAL_RE = re.compile(r"\b(my|mine|mera|meri|mere|mujhe|mujhko|am i|do i|have i|can i|main|mai|i have|i am)\b", re.I)
RECORD_INTENTS = {"attendance", "marks", "fees", "timetable", "profile", "placement_eligibility", "placement_status"}
SAFETY_RE = re.compile(r"\b(ragg\w*|harass\w*|molest\w*|assault\w*|threat\w*|blackmail\w*|bullied|bullying|suicid\w*)\b", re.I)
INFO_ASK_RE = re.compile(r"\b(policy|rules?|helpline|committee|what is|what are|how (do|to|can)|procedure|process|kya hai|about|punishment|law)\b", re.I)
VICTIM_RE = re.compile(r"\b(me|mujhe|my|mera|meri|i am|i'm|someone|somebody|senior|seniors|kisi)\b", re.I)
PROBLEM_RE = re.compile(r"\b(not working|not generated|not received|not updated|broken|kharab|damaged|leaking|no water|wrong|galat|slow|stopped|missing|failed)\b", re.I)
QUESTION_RE = re.compile(r"\b(how|what|when|where|which|who|why|process|procedure|policy|rules?|kaise|kab|kya|kahan|kitni|kitna|batao|tell me)\b", re.I)

# intent -> [(regex, weight)]  (weights add up, capped at 1)
RULES: dict[str, list[tuple[str, float]]] = {
    "attendance": [(r"\battendance\b", 0.7), (r"\b(bunk|detention|detained|short ?age)\b", 0.5)],
    "marks": [(r"\b(marks|scores?|grades?|result)\b", 0.6), (r"\bct[\s\-]?[12]\b|\bclass tests?\b|\binternals?\b|\bsessional\b", 0.5)],
    "fees": [(r"\b(fees?|dues?|outstanding|balance)\b", 0.6), (r"\b(pending|baki|paid|pay)\b", 0.3)],
    "timetable": [(r"\b(time ?table|schedule|lectures?|classes)\b", 0.6), (r"\b(today|tomorrow|aaj|kal|monday|tuesday|wednesday|thursday|friday|saturday)\b", 0.3)],
    "profile": [(r"\b(cgpa|backlogs?|roll (no|number)|section|my details|my profile)\b", 0.7)],
    "placement_drives": [(r"\b(drives?|companies|recruiters?|openings|recruitment)\b", 0.6), (r"\b(upcoming|open|new|list)\b", 0.3)],
    "placement_eligibility": [(r"\beligib\w*", 0.8), (r"\bcut ?off\b", 0.3)],
    "placement_apply": [(r"\b(apply|register|enrol\w*|enroll\w*)\b", 0.6), (r"\b(drive|company|placement)\b", 0.3)],
    "placement_status": [(r"\b(shortlist\w*|applied|applications?|selected)\b", 0.6)],
    "placement_stats": [(r"\b(package|ctc|lpa|placed|statistics|stats|placement record|top recruiters?|highest|average)\b", 0.7)],
    "ticket_create": [(r"\b(complain\w*|ticket|grievance|report an issue)\b", 0.7),
                      (r"\b(not working|broken|kharab|damaged|leaking|no water|not received|not generated|wrong|galat|slow)\b", 0.5),
                      (r"\b(raise|create|log|file|register|darj)\b", 0.3)],
    "ticket_status": [(r"\btkt[\s\-]?\d+\b", 0.9), (r"\b(status|update|track|resolved)\b.*\b(ticket|complaint|issue)\b", 0.8),
                      (r"\b(ticket|complaint)s?\b.*\b(status|update|resolved)\b", 0.8), (r"\bmy (open )?(tickets|complaints)\b", 0.7)],
    "human_handoff": [(r"\b(human|real person|insaan|live agent|representative|staff se|escalate)\b", 0.9)],
    "events_info": [(r"\b(events?|hackathons?|workshops?|fests?|clubs?|competitions?|seminars?|tournaments?|masterclass)\b", 0.7), (r"\b(upcoming|coming up|register for)\b", 0.15)],
    "calendar_info": [(r"\b(academic calendar|exam dates?|exam schedule|date ?sheet|holiday list|holidays?|last date|deadlines?|semester break)\b", 0.8),
                      (r"\bwhen\b.*\b(exams?|results?|classes (start|begin)|semester)\b", 0.6)],
    "library_info": [(r"\b(library|librarian|reading room|borrow\w*|digital library)\b", 0.8), (r"\bbooks?\b", 0.3)],
    "campus_info": [(r"\b(where is|where can i find|location of|directions? to|how (do i|to|can i) (reach|get to)|which building|campus map)\b", 0.8),
                    (r"\b(auditorium|sports complex|medical cent(re|er)|transport bay|innovation cent(re|er)|cafeteria|canteen|parking|gym)\b", 0.4)],
    "faculty_info": [(r"\b(my (assigned )?(classes|students|subjects)|assigned (classes|subjects)|students in my|faculty dashboard)\b", 0.8)],
    "greeting": [(r"^\s*(hi+|hello|hey|namaste|good (morning|evening|afternoon))\b[\s!.]*$", 0.9)],
    "thanks_bye": [(r"\b(thanks|thank you|shukriya|dhanyavaad|bye|goodbye|tysm)\b", 0.8)],
    "out_of_scope": [(r"\b(weather|mausam|joke|cricket|ipl|movie|song|bitcoin|recipe|prime minister|capital of)\b", 0.9)],
}
WEIGHTS = {"clf": 0.45, "rule": 0.30, "ctx": 0.15, "probe": 0.10}


@dataclass
class Candidate:
    intent: str
    score: float
    parts: dict


@dataclass
class Plan:
    candidates: list[Candidate]
    safety: bool = False
    clarify: list[str] = field(default_factory=list)
    classifier_top: str = ""
    agreement: bool = True
    probe_score: float = 0.0
    notes: list[str] = field(default_factory=list)

    @property
    def intent(self):
        return self.candidates[0].intent

    @property
    def confidence(self):
        return self.candidates[0].score


def _rule_score(intent: str, text: str) -> float:
    return min(1.0, sum(w for pat, w in RULES.get(intent, []) if re.search(pat, text, re.I)))


def _ctx_score(intent: str, text: str, entities: dict, user: dict | None) -> float:
    personal = bool(PERSONAL_RE.search(text))
    s = 0.0
    if intent in RECORD_INTENTS:
        s += 0.5 if personal else -0.5           # keeps "what is the fee structure" away from record intents
        s += 0.2 if user else 0.0
    if intent == "knowledge":
        s += 0.4 if (QUESTION_RE.search(text) and not personal) else 0.0
    if intent == "ticket_create" and PROBLEM_RE.search(text) and not re.match(r"\s*(how|what|when|where|which)\b", text, re.I):
        s += 0.4
    if intent == "placement_apply" and entities.get("company"):
        s += 0.5
    if intent in ("placement_eligibility", "placement_status") and entities.get("company"):
        s += 0.3
    if intent == "ticket_status" and entities.get("ticket_code"):
        s += 0.8
    if intent == "faculty_info":
        s += 0.4 if user and user.get("role") in ("faculty", "admin") else -0.6
    if intent == "timetable" and user and user.get("role") == "faculty":
        s -= 0.2
    if intent == "timetable" and entities.get("day"):
        s += 0.3
    if intent == "attendance" and entities.get("subject"):
        s += 0.3
    return max(-0.5, min(1.0, s))


def plan(text: str, user: dict | None, entities: dict, clf_top: list[tuple[str, float]]) -> Plan:
    probs = dict(clf_top)
    probe = knowledge_agent.search(text, 1)
    probe_score = probe[0][1] if probe else 0.0
    probe_norm = min(1.0, probe_score / 0.45)
    pool = set(probs) | {i for i in RULES if _rule_score(i, text) >= 0.5} | {"knowledge"}
    cands = []
    for intent in pool:
        clf = probs.get(intent, 0.0)
        rule = _rule_score(intent, text)
        if intent == "knowledge":
            rule = max(rule, 0.4 if QUESTION_RE.search(text) else 0.0)
        ctx = _ctx_score(intent, text, entities, user)
        pr = probe_norm if intent == "knowledge" else 0.0
        score = WEIGHTS["clf"] * clf + WEIGHTS["rule"] * rule + WEIGHTS["ctx"] * ctx + WEIGHTS["probe"] * pr
        cands.append(Candidate(intent, round(max(score, 0.0), 4), {"clf": round(clf, 3), "rule": round(rule, 3), "ctx": round(ctx, 3), "probe": round(pr, 3)}))
    cands.sort(key=lambda c: -c.score)
    p = Plan(cands, classifier_top=clf_top[0][0], probe_score=round(probe_score, 3))
    p.agreement = cands[0].intent == p.classifier_top

    # --- safety override: danger words always create a critical ticket for human review ---
    informational = INFO_ASK_RE.search(text) and not re.search(r"\b(is|are|was|being|been)\s+(ragg|harass|bull|threat)\w*|\b(ragging|harass\w*|threat\w*)\s+(me|my|on me)\b|\bragging me\b|\bharassed by\b", text, re.I)
    if SAFETY_RE.search(text) and not informational:
        p.safety = True
        p.candidates = [Candidate("ticket_create", 1.0, {"safety": 1.0})] + [c for c in cands if c.intent != "ticket_create"]
        p.notes.append("safety_override")
        return p
    if not p.agreement:
        p.notes.append(f"rerouted:{p.classifier_top}->{cands[0].intent}")
    # --- optional free-LLM tie-breaker: only on close calls ---
    if llm.available() and (cands[0].score - cands[1].score) < 0.08:
        opts = [c.intent for c in cands[:3]]
        ans = llm.generate("You route college helpdesk messages. Reply with exactly one label from the list, nothing else.",
                           f"Labels: {', '.join(opts)}\nMessage: {text}\nBest label:", max_tokens=8)
        if ans and ans.strip().lower() in opts and ans.strip().lower() != cands[0].intent:
            pick = ans.strip().lower()
            p.candidates = [c for c in cands if c.intent == pick] + [c for c in cands if c.intent != pick]
            p.notes.append(f"llm_tiebreak:{pick}")
            cands = p.candidates
    # --- ambiguity -> clarification (only when two different record/action intents tie and the score is low) ---
    top, second = cands[0], cands[1]
    if top.score < 0.45 and (top.score - second.score) < 0.04 and top.intent != "knowledge" and second.intent != "knowledge":
        p.clarify = [top.intent, second.intent]
        p.notes.append("ambiguous")
    return p


# ---------------- post-verification ----------------
_STOP = {"what", "when", "where", "which", "about", "does", "have", "with", "your", "from", "that", "this",
         "please", "tell", "show", "college", "kitna", "kitni", "hota", "hoti"}


def verify(ctx: Ctx, res: Result) -> tuple[bool, str]:
    """Cross-check an agent output. Returns (ok, reason)."""
    if res.data.get("needs_login") or res.agent in ("smalltalk", "guardrail", "escalation"):
        return True, "n/a"
    if res.confidence < 0.35:
        return False, "low_confidence"
    if res.agent == "knowledge" and res.sources:
        q = {t for t in re.findall(r"[a-z]{4,}", ctx.message.lower()) if t not in _STOP}
        stems = {t[:5] for t in q}
        body = " ".join(f"{s['doc']} {s['section']}" for s in res.sources).lower() + " " + res.reply.lower()
        if stems and not any(st in body for st in stems) and res.confidence < 0.8:
            return False, "no_lexical_grounding"
    return True, "ok"
