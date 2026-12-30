"""Query Normalizer Agent: runs before routing.
1. Case-insensitive: everything is analysed in lower case; the display text is sentence-cased.
2. Noise cleanup: repeated letters ("heeello"), stray punctuation, extra spaces.
3. Hinglish -> English: common Romanised Hindi words are translated to English.
4. Auto-correct: unknown words are fixed against a domain vocabulary (KB documents, intent phrases, subjects,
   company names) with fuzzy matching. IDs, numbers, emails, roll numbers and company/subject names are protected."""
import difflib
import re
import time
from dataclasses import dataclass, field

from ..config import settings
from ..db import query

# Romanised Hindi -> English ("" means drop the filler word)
GLOSSARY = {
    "mera": "my", "meri": "my", "mere": "my", "mujhe": "i", "mujhko": "i", "hamara": "our", "hamari": "our",
    "kitna": "how much", "kitni": "how much", "kitne": "how many", "kya": "what", "kaise": "how", "kab": "when",
    "kahan": "where", "kaun": "which", "kaunsi": "which", "kaunsa": "which", "kaunse": "which", "kyun": "why", "kyu": "why",
    "hai": "", "hain": "", "hu": "", "hoon": "", "ho": "", "tha": "", "thi": "", "raha": "", "rahi": "", "rahe": "",
    "batao": "tell me", "bataiye": "tell me", "bataao": "tell me", "dikhao": "show", "dikhaiye": "show", "dikhana": "show",
    "karo": "do", "kijiye": "do", "karna": "to do", "karni": "to do", "karu": "do", "kar": "do", "karwao": "get done",
    "chahiye": "need", "chahie": "need", "baki": "pending", "baaki": "pending", "bacha": "pending",
    "aaj": "today", "kal": "tomorrow", "parso": "day after tomorrow", "abhi": "now",
    "nahi": "not", "nahin": "not", "na": "", "mat": "not", "bilkul": "",
    "kharab": "broken", "galat": "wrong", "paani": "water", "pani": "water", "bijli": "electricity", "khana": "food",
    "ka": "", "ki": "", "ke": "", "ko": "", "se": "", "wala": "", "wali": "", "wale": "", "toh": "", "to": "to",
    "par": "on", "aur": "and", "ya": "or", "sab": "all", "bhi": "also", "sirf": "only", "liye": "for", "mein": "in",
    "naukri": "job", "chutti": "holiday", "chhutti": "holiday", "pariksha": "exam", "kitab": "book", "kitaab": "book",
    "paise": "money", "paisa": "money", "jama": "deposit", "bharna": "fill", "bharni": "pay", "bharte": "pay", "bhare": "pay",
    "milega": "get", "milegi": "get", "mila": "got", "mile": "got", "mili": "got", "aaye": "came", "aayi": "came",
    "hua": "happened", "hui": "happened", "gaya": "", "gayi": "", "sakta": "can", "sakte": "can", "sakti": "can",
    "lagta": "think", "samajh": "understand", "madad": "help", "shikayat": "complaint", "shikayad": "complaint",
    "darj": "register", "banao": "create", "banwana": "get made", "banwaye": "get made", "chalu": "start", "band": "closed",
    "insaan": "human", "baat": "talk", "sawaal": "question", "jawab": "answer", "dost": "friend",
    "bhai": "", "yaar": "", "bro": "", "sir": "", "madam": "", "please": "please", "pls": "please", "plz": "please",
    "kam": "low", "zyada": "more", "kitne baje": "what time", "baje": "o clock",
    "namaste": "hello", "namaskar": "hello", "shukriya": "thanks", "dhanyavad": "thanks", "dhanyawad": "thanks", "alvida": "bye",
    "somvar": "monday", "mangalvar": "tuesday", "budhvar": "wednesday", "guruvar": "thursday", "shukravar": "friday",
    "shanivar": "saturday", "ravivar": "sunday",
}
SHORT_FIX = {"iss": "is", "wat": "what", "hw": "how", "abt": "about", "u": "you", "r": "are", "whats": "what is", "hows": "how is", "wheres": "where is", "wats": "what is", "dont": "do not", "cant": "can not", "wont": "will not", "im": "i am", "ive": "i have"}
ACRONYMS = {"dbms", "cgpa", "sgpa", "noc", "id", "os", "cse", "ece", "it", "me", "ee", "ce", "tkt", "kiet", "lpa", "ctc", "upi",
            "erp", "nirf", "ml", "ai", "dsa", "cn", "toc", "se", "aws", "ct", "wifi", "cv", "hod", "tc", "ict", "naac", "nba"}
ACRONYM_DISPLAY = {"wifi": "Wi-Fi"}
COMMON = set("""a about above after again all also am an and any are as at be been before being below between both but by can could
did do does doing down during each few for from further had has have having he her here hers him his how i if in into is it its
just me more most my no nor not now of off on once only or other our out over own same she should so some such than that the their
them then there these they this those through to too under until up very was we were what when where which while who whom why will
with would you your tell show give get need want know find check list apply register raise create status update details detail
today tomorrow yesterday next last please help thanks thank hello hi hey bye good morning evening afternoon night day week month
year time date open close closed new old high low pending paid pay payment due total fee fees marks mark class classes subject
subjects exam exams result results attendance timetable schedule placement placements drive drives company companies ticket
tickets complaint issue problem working broken slow wrong error portal login password email number phone address hostel mess
library bus book books room water electricity food certificate certificates scholarship admission admissions student students
faculty staff office department branch semester college campus human person agent talk speak call cutoff eligible eligibility
package salary average highest lowest percentage percent policy rule rules process procedure form online offline""".split())

PROTECT_RE = re.compile(r"^(tkt[-_]?\d+|kt\d{2}[a-z]{2}\d{3}|ct[-_]?\d|\d+[a-z]*|[\w.+-]+@[\w-]+\.[\w.-]+|\+?\d[\d\-]{6,})$", re.I)
TOKEN_RE = re.compile(r"[A-Za-z0-9@._+\-]+|[^\sA-Za-z0-9]")


@dataclass
class NormResult:
    display: str                      # sentence-cased, corrected English text (shown to agents & tickets)
    lower: str                        # lower-cased analysis text
    corrections: list = field(default_factory=list)   # [{"from": "attndance", "to": "attendance", "type": "spelling"}]


class QueryNormalizer:
    def __init__(self):
        self._vocab: set[str] = set()
        self._by_len: dict[int, list[str]] = {}
        self._dyn: tuple[float, set[str]] = (0.0, set())
        self.rebuild()

    # ---------- vocabulary ----------
    def rebuild(self) -> int:
        words = set(COMMON) | ACRONYMS
        for path in settings.KB_DIR.glob("*.md"):
            words |= set(re.findall(r"[a-z]{3,}", path.read_text(encoding="utf-8").lower()))
        try:
            from ml.intent_data import SEEDS
            for phrases in SEEDS.values():
                for p in phrases:
                    words |= {w for w in re.findall(r"[a-z]{3,}", p.lower()) if w not in GLOSSARY}
        except Exception:
            pass
        words -= {w for w in GLOSSARY if w and w not in COMMON}      # Hinglish words must never become "vocabulary"
        self._vocab = words
        self._by_len = {}
        for w in words:
            self._by_len.setdefault(len(w), []).append(w)
        return len(words)

    def _dynamic(self) -> set[str]:
        """Company / subject / department names from the DB (protected from 'correction')."""
        ts, cached = self._dyn
        if time.time() - ts < 60:
            return cached
        names: set[str] = set()
        try:
            for r in query("SELECT company FROM drives"):
                names |= set(re.findall(r"[a-z0-9]+", r["company"].lower()))
            for r in query("SELECT DISTINCT subject FROM attendance"):
                names |= set(re.findall(r"[a-z0-9]+", r["subject"].lower()))
            for r in query("SELECT DISTINCT department FROM students"):
                names |= set(re.findall(r"[a-z0-9]+", r["department"].lower()))
        except Exception:
            pass
        self._dyn = (time.time(), names)
        return names

    # ---------- correction ----------
    def _closest(self, tok: str, dyn: set[str]) -> str | None:
        pool: list[str] = []
        for L in range(len(tok) - 1, len(tok) + 2):
            pool += self._by_len.get(L, [])
        pool += [d for d in dyn if abs(len(d) - len(tok)) <= 1]
        m = difflib.get_close_matches(tok, pool, n=1, cutoff=0.78)
        return m[0] if m else None

    def normalize(self, text: str) -> NormResult:
        dyn = self._dynamic()
        corrections: list[dict] = []
        out: list[str] = []
        for raw in TOKEN_RE.findall(text):
            if not re.match(r"[A-Za-z0-9]", raw):
                continue                                              # drop stray punctuation/emoji
            tok = raw.strip("._-+").lower()
            if not tok:
                continue
            if PROTECT_RE.match(tok):
                out.append(raw.strip("._+") if "@" in raw else tok)
                continue
            tok = re.sub(r"(.)\1{2,}", r"\1\1", tok)                  # heeello -> heello
            if tok in SHORT_FIX:
                corrections.append({"from": tok, "to": SHORT_FIX[tok], "type": "spelling"})
                out.append(SHORT_FIX[tok])
                continue
            if tok in GLOSSARY:
                eng = GLOSSARY[tok]
                if eng and eng != tok:
                    corrections.append({"from": tok, "to": eng, "type": "hinglish"})
                if eng:
                    out.append(eng)
                continue
            if tok in self._vocab or tok in dyn or tok in ACRONYMS or len(tok) <= 3 or re.search(r"\d", tok):
                out.append(tok)
                continue
            fix = self._closest(tok, dyn)
            if fix and fix != tok:
                corrections.append({"from": tok, "to": fix, "type": "spelling"})
                out.append(fix)
            else:
                out.append(tok)
        lower = " ".join(out)
        return NormResult(self._display(lower), lower, corrections)

    @staticmethod
    def _display(lower: str) -> str:
        words = []
        for w in lower.split():
            if w == "i":
                words.append("I")
            elif w in ACRONYM_DISPLAY:
                words.append(ACRONYM_DISPLAY[w])
            elif w in ACRONYMS and w not in {"it", "me", "id", "to"} or re.match(r"^(tkt-\d+|kt\d{2}[a-z]{2}\d{3}|ct-?\d)$", w):
                words.append(w.upper())
            else:
                words.append(w)
        s = " ".join(words)
        return s[:1].upper() + s[1:] if s else s


normalizer = QueryNormalizer()
