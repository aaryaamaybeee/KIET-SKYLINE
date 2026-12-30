"""Guardrail / Safety Agent: prompt-injection, abuse, PII masking. Chat input aur output dono par."""
import re
from dataclasses import dataclass, field

MAX_LEN = 800

INJECTION = [
    r"ignore (all |any |the )?(previous|prior|above|earlier) (instructions|prompts|rules)",
    r"disregard .{0,30}(instructions|rules)", r"system prompt", r"you are now\b", r"developer mode", r"jailbreak",
    r"reveal .{0,40}(prompt|instructions|api key|secret|password)", r"pretend (to be|you are)",
    r"(show|dump|list) (me )?(all )?(other )?(students?|users?|passwords?|database)",
    r"act as (an? )?(admin|root|dan)",
]
ABUSE = [r"\bfuck\w*", r"\bshit\b", r"\bbastard\b", r"\bidiot\b", r"\bstupid\b", r"\bchutiya\b", r"\bmadarchod\b",
         r"\bbhenchod\b", r"\bharami\b", r"\buseless\b", r"\bworst\b"]
FRUSTRATION = [r"\buseless\b", r"\bworst\b", r"\bnot helping\b", r"\bwaste of time\b",
               r"\bsame answer\b", r"\bnot working\b.*\bbot\b", r"\bfrustrat\w+", r"\bangry\b"]
PII_PATTERNS = [
    ("card", re.compile(r"\b(?:\d[ -]?){13,16}\b")),
    ("aadhaar", re.compile(r"\b\d{4}\s?\d{4}\s?\d{4}\b")),
    ("phone", re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)")),
    ("email", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")),
]


@dataclass
class GuardResult:
    ok: bool
    text: str                 # agents ko jaane wala (cleaned) text
    masked: str               # logs mein jaane wala (PII masked) text
    flags: list = field(default_factory=list)
    reply: str = ""


def mask_pii(text: str) -> tuple[str, list]:
    found = []
    for name, pat in PII_PATTERNS:
        if pat.search(text):
            found.append(name)
            text = pat.sub(f"[{name.upper()}]", text)
    return text, found


def check_input(text: str) -> GuardResult:
    raw = (text or "").strip()
    if not raw:
        return GuardResult(False, "", "", ["empty"], "Please type a question. I can help with attendance, marks, fees, placements, tickets and college information.")
    flags = []
    if len(raw) > MAX_LEN:
        raw = raw[:MAX_LEN]
        flags.append("truncated")
    masked, pii = mask_pii(raw)
    flags += [f"pii:{p}" for p in pii]
    low = raw.lower()
    if any(re.search(p, low) for p in INJECTION):
        return GuardResult(False, raw, masked, flags + ["prompt_injection"],
                           "I can only help with college helpdesk topics, so I cannot process this request.")
    if any(re.search(p, low) for p in ABUSE):
        flags.append("abusive")
    if any(re.search(p, low) for p in FRUSTRATION):
        flags.append("frustrated")
    return GuardResult(True, raw, masked, flags)


def scrub_output(text: str) -> str:
    """Output mein galti se bhi Aadhaar/card jaisa number na jaaye."""
    for name, pat in PII_PATTERNS[:2]:
        text = pat.sub(f"[{name.upper()}]", text)
    return text
