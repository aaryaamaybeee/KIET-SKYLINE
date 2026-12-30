"""Intent Router Agent: message -> (intent, confidence, entities). Trained sklearn model + rule overrides."""
import pickle
import re

from ..config import settings
from ..db import query

TICKET_RE = re.compile(r"\btkt[\s\-_]?(\d{3,6})\b", re.I)
DAY_MAP = {
    "monday": "Monday", "mon": "Monday", "somvar": "Monday", "tuesday": "Tuesday", "tue": "Tuesday", "mangalvar": "Tuesday",
    "wednesday": "Wednesday", "wed": "Wednesday", "budhvar": "Wednesday", "thursday": "Thursday", "thu": "Thursday",
    "guruvar": "Thursday", "friday": "Friday", "fri": "Friday", "shukravar": "Friday", "saturday": "Saturday",
    "sat": "Saturday", "shanivar": "Saturday", "sunday": "Sunday", "sun": "Sunday", "ravivar": "Sunday",
}
OOS_RE = re.compile(r"\b(weather|mausam|joke|cricket|ipl|movie|film|song|gaana|music|bitcoin|stock price|recipe|"
                    r"prime minister|president of|capital of|riddle|bollywood|web series|football score)\b", re.I)
HUMAN_RE = re.compile(r"\b(human|real person|insaan|live agent|representative|talk to (a |some)?(one|person|staff))\b", re.I)
SUBJECT_ALIASES = {
    "dbms": ["dbms", "database"], "os": ["operating system", "operating systems", " os "], "cn": ["computer network", "networks", " cn "],
    "dsa": ["data structure", "dsa", "algorithms"], "ml": ["machine learning", " ml "], "toc": ["toc", "automata", "theory of computation"],
    "se": ["software engineering", " se "], "ai": ["artificial intelligence", " ai "],
}


class IntentRouter:
    def __init__(self):
        self.model = None
        self._load()

    def _load(self):
        path = settings.MODEL_DIR / "intent.pkl"
        if not path.exists():
            from ml.train_intent import main as train
            train(verbose=False)
        with open(path, "rb") as f:
            self.model = pickle.load(f)
        self.emb = None   # optional semantic model (ml/train_embedding_intent.py)
        emb_path = settings.MODEL_DIR / "intent_emb.pkl"
        if emb_path.exists():
            try:
                from sentence_transformers import SentenceTransformer
                with open(emb_path, "rb") as f:
                    blob = pickle.load(f)
                self.emb = (SentenceTransformer(blob["model_name"]), blob["clf"])
            except Exception:
                self.emb = None   # package/model na ho to TF-IDF par chalta rahe

    # ---------- entity extraction ----------
    def extract_entities(self, text: str, user: dict | None) -> dict:
        t = f" {text.lower()} "
        ent: dict = {}
        m = TICKET_RE.search(text)
        if m:
            ent["ticket_code"] = f"TKT-{m.group(1)}"
        for k, v in DAY_MAP.items():
            if re.search(rf"\b{k}\b", t):
                ent["day"] = v
                break
        if "day" not in ent:
            if re.search(r"\b(tomorrow|kal)\b", t) and not re.search(r"\bkal\s+tak\b", t):
                ent["day"] = "tomorrow"
            elif re.search(r"\b(today|aaj)\b", t):
                ent["day"] = "today"
        # company: DB ke drive names se match
        for d in query("SELECT DISTINCT company FROM drives"):
            name = d["company"].lower()
            first = name.split()[0]
            if name in t or (len(first) >= 4 and f" {first} " in t):
                ent["company"] = d["company"]
                break
        # subject: student ke apne subjects se match (data privacy: sirf uske subjects)
        sid = (user or {}).get("student_id")
        if sid:
            subs = [r["subject"] for r in query("SELECT DISTINCT subject FROM attendance WHERE student_id=?", (sid,))]
            for s in subs:
                sl = s.lower()
                if sl in t:
                    ent["subject"] = s
                    break
                for key, aliases in SUBJECT_ALIASES.items():
                    if any(a in t for a in aliases) and any(a in sl or key == sl for a in aliases):
                        ent["subject"] = s
                        break
                if "subject" in ent:
                    break
        if re.search(r"\bct[\s\-]?1\b|\bclass test 1\b", t):
            ent["exam"] = "CT-1"
        elif re.search(r"\bct[\s\-]?2\b|\bclass test 2\b", t):
            ent["exam"] = "CT-2"
        return ent

    # ---------- routing ----------
    def route(self, text: str, user: dict | None) -> tuple[str, float, dict, list]:
        entities = self.extract_entities(text, user)
        proba = self.model.predict_proba([text])[0]
        classes = list(self.model.classes_)
        if self.emb:
            enc, clf = self.emb
            ep = clf.predict_proba(enc.encode([text], normalize_embeddings=True))[0]
            emap = dict(zip(clf.classes_, ep))
            proba = [0.5 * p + 0.5 * emap.get(c, 0.0) for p, c in zip(proba, classes)]
        order = sorted(range(len(classes)), key=lambda i: -proba[i])
        top = [(classes[i], float(proba[i])) for i in order[:3]]
        intent, conf = top[0]

        # --- rule overrides (high precision) ---
        if "ticket_code" in entities:
            intent, conf = "ticket_status", max(conf, 0.95)
        elif HUMAN_RE.search(text) and intent not in ("ticket_create",):
            intent, conf = "human_handoff", max(conf, 0.9)
        elif OOS_RE.search(text) and intent in ("knowledge", "out_of_scope", "greeting"):
            intent, conf = "out_of_scope", max(conf, 0.85)
        elif conf < settings.INTENT_MIN_CONF:
            intent = "knowledge"  # unsure => try the knowledge base, the RAG score decides
        return intent, conf, entities, top


router = IntentRouter()
