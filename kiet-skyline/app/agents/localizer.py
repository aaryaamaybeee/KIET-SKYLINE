"""Language layer: English or Hinglish (Roman Hindi mixed with English terms).

Agents always produce English. This module renders the final reply in the language the user wants:
  lang="auto"     -> Hinglish if the query contains Hinglish words, otherwise English (default)
  lang="en"       -> always English
  lang="hinglish" -> always Hinglish
Knowledge-base answers come from English documents, so in Hinglish mode they get a Hinglish lead-in and the
document text stays in English (no invented translations of official content). Data values (names, numbers,
dates, company names) are never altered.
"""
import re

# Hinglish words that are also normal English words must not switch the language by themselves.
AMBIGUOUS = {"to", "please", "sir", "madam", "bro", "pls", "plz", "ho", "hu", "kar", "band", "par", "mat", "na", "bhai", "yaar", "bilkul"}


def detect(corrections: list[dict]) -> str:
    hits = [c for c in corrections if c.get("type") == "hinglish" and c.get("from", "").lower() not in AMBIGUOUS]
    return "hinglish" if hits else "en"


def resolve(lang: str, corrections: list[dict]) -> str:
    if lang in ("en", "hinglish"):
        return lang
    return detect(corrections)


N = r"(\d+(?:\.\d+)?)"
# (compiled pattern, replacement). Order matters: specific patterns first.
RULES = [
    # ---- generic / auth / guardrail
    (r"This feature is only available for student accounts\.", "Yeh feature sirf student account ke liye available hai."),
    (r"This needs your personal records, so please log in first and ask again\.", "Yeh aapke personal records se juda hai, isliye pehle login kijiye aur phir poochiye."),
    (r"Please type a question\. I can help with attendance, marks, fees, placements, tickets and college information\.",
     "Kripya apna sawaal likhiye. Main attendance, marks, fees, placements, tickets aur college ki jaankari me madad kar sakta hoon."),
    (r"I can only help with college helpdesk topics, so I cannot process this request\.",
     "Main sirf college helpdesk ke topics me madad kar sakta hoon, isliye yeh request process nahi kar sakta."),
    (r"I understand you're upset — let me try to help\.", "Main samajhta hoon aap pareshaan hain — main madad karne ki koshish karta hoon."),
    (r"I want to be sure I route this correctly\. Did you mean: (.+)\?", lambda m: "Main sahi jagah bhejna chahta hoon. Kya aapka matlab tha: " + m.group(1).replace(" or ", " ya ") + "?"),
    # ---- smalltalk
    (r"Hello( [^!]+)?! 👋 I'm the KIET Skyline helpdesk assistant\. Ask me about attendance, marks, fees, placements, certificates or raise a complaint\.",
     lambda m: f"Namaste{m.group(1) or ''}! 👋 Main KIET Skyline helpdesk assistant hoon. Mujhse attendance, marks, fees, placements, certificates ke baare me poochiye ya complaint darj kijiye."),
    (r"You're welcome! Come back anytime\. 🙂", "Aapka swagat hai! Kabhi bhi wapas aaiye. 🙂"),
    (r"That's outside what I can help with\. I can answer college questions, show your records, handle placements and raise tickets\.",
     "Yeh meri madad ke dayre se bahar hai. Main college ke sawaalon ke jawab de sakta hoon, aapke records dikha sakta hoon, placements sambhal sakta hoon aur tickets bana sakta hoon."),
    # ---- attendance
    (r"Attendance data is not available yet\.", "Attendance ka data abhi available nahi hai."),
    (rf"Overall attendance: {N}% \((\d+)/(\d+) classes\)\.", r"Kul attendance: \1% (\2/\3 classes)."),
    (rf"Overall attendance is {N}%\.", r"Kul attendance \1% hai."),
    (rf"(.+?): {N}% \((\d+)/(\d+)\), attend the next (\d+) classes to reach 75%\.", r"\1: \2% (\3/\4), 75% tak pahunchne ke liye agli \5 classes attend kijiye."),
    (r", you can miss (\d+) more class\(es\)", r", aap abhi \1 aur class miss kar sakte hain"),
    (r"You are not short in any subject\. Every subject is at or above 75%\.", "Aap kisi bhi subject me short nahi hain. Har subject 75% ya usse upar hai."),
    # ---- marks / fees / timetable / profile
    (r"No marks found for that selection yet\.", "Is selection ke liye abhi koi marks nahi mile."),
    (rf"Your marks \(overall {N}%\):", r"Aapke marks (overall \1%):"),
    (r"No fee records found\.", "Koi fee record nahi mila."),
    (r"Total fee outstanding: ₹", "Kul baaki fee: ₹"),
    (r"(₹[\d,]+) paid of (₹[\d,]+)", r"\2 me se \1 jama"),
    (r" — (₹[\d,]+) (overdue|pending) \(due ([\d-]+)\)", r" — \1 \2 hai (last date \3)"),
    (r"Sunday is a holiday — no classes\.", "Sunday ko chhutti hai — koi class nahi."),
    (r"No timetable data found for (\w+)\.", r"\1 ke liye timetable data nahi mila."),
    (r"Your classes on (\w+):", r"\1 ko aapki classes:"),
    (r"Active backlogs:", "Active backlogs:"),
    # ---- placement
    (r"Placement registration is only available for student accounts\.", "Placement registration sirf student account ke liye available hai."),
    (r"No open placement drives right now\.", "Abhi koi open placement drive nahi hai."),
    (r"(\d+) open drives:", r"\1 open drives hain:"),
    (r"Log in to see which ones you're eligible for\.", "Kaun si drives ke liye aap eligible hain yeh dekhne ke liye login kijiye."),
    (r"\| apply by ([\d-]+)", r"| apply karne ki last date \1"),
    (r"Yes, you are eligible for (.+?)\. Apply by ([\d-]+)\.", r"Haan, aap \1 ke liye eligible hain. \2 tak apply kijiye."),
    (r"You are not eligible for (.+?): ", r"Aap \1 ke liye eligible nahi hain: "),
    (r"You're eligible for (\d+) of (\d+) open drives\.", r"Aap \2 me se \1 open drives ke liye eligible hain."),
    (r"Not eligible:", "Eligible nahi:"),
    (r"registration closed", "registration band ho chuka hai"),
    (r"only for year (\d+) students", r"sirf year \1 ke students ke liye"),
    (r"branch (\w[\w-]*) not listed \((.+?)\)", r"branch \1 list me nahi hai (\2)"),
    (rf"CGPA {N} is below cut-off {N}", r"CGPA \1 cut-off \2 se kam hai"),
    (r"(\d+) backlog\(s\), max allowed (\d+)", r"\1 backlog(s) hain, maximum \2 allowed hain"),
    (rf"already placed in dream category \({N} LPA\)", r"aap dream category (\1 LPA) me pehle se placed hain"),
    (rf"already placed \({N} LPA\); only dream drives \(≥([\d.]+) LPA\) allowed", r"aap pehle se placed hain (\1 LPA); sirf dream drives (≥\2 LPA) allowed hain"),
    (r"You have no eligible open drives to apply to right now\.", "Abhi aapke liye apply karne layak koi eligible open drive nahi hai."),
    (r"Which company do you want to apply to\? Eligible drives:", "Aap kis company me apply karna chahte hain? Eligible drives:"),
    (r"No open drive was found for (.+?)\.", r"\1 ke liye koi open drive nahi mili."),
    (r"Can't register you for (.+?): ", r"Aapko \1 ke liye register nahi kar sakte: "),
    (r"You have already applied to (.+?)\.", r"Aap \1 me pehle hi apply kar chuke hain."),
    (r"✅ Registered for (.+?) \((.+?)\)\. Attend all rounds — absence after registration leads to a one-month debarment\.",
     r"✅ Aap \1 (\2) ke liye register ho gaye hain. Saare rounds attend kijiye — registration ke baad absent rehne par ek mahine ka debarment hota hai."),
    (r"You haven't applied to any drive yet\.", "Aapne abhi tak kisi drive me apply nahi kiya hai."),
    (r"Your applications:", "Aapki applications:"),
    (r", drive on ([\d-]+)", r", drive \1 ko"),
    (r"Placement statistics are not available yet\.", "Placement statistics abhi available nahi hain."),
    (rf"Placement snapshot: (\d+) of (\d+) final-year students placed \({N}%\)\.", r"Placement snapshot: \2 final-year students me se \1 placed hain (\3%)."),
    (r"Average package ([\d.]+) LPA \| Highest ([\d.]+) LPA", r"Average package \1 LPA | Sabse zyada \2 LPA"),
    # ---- tickets / escalation / knowledge
    (r"✅ Ticket (\S+) created\.", r"✅ Ticket \1 ban gaya hai."),
    (r"Department: (.+?) \| Priority: (\w+) \| Expected response: within (\d+)h\.", r"Department: \1 | Priority: \2 | Jawab ka samay: \3 ghante ke andar."),
    (r"This is marked critical and sent straight to the Grievance Cell\. If you are in danger right now, call campus security or 112\.",
     "Yeh critical mark hua hai aur seedha Grievance Cell ko bheja gaya hai. Agar aap abhi khatre me hain to campus security ya 112 par call kijiye."),
    (r"I couldn't find ticket (\S+) on your account\.", r"Aapke account par ticket \1 nahi mila."),
    (r"You have no tickets yet\.", "Aapka abhi tak koi ticket nahi hai."),
    (r"Your recent tickets:", "Aapke recent tickets:"),
    (r"⚠ SLA breached", "⚠ SLA breach ho chuka hai"),
    (r"I'm sorry I couldn't solve this\. I've passed it to a human: ticket (\S+) \((.+?)\)\. They'll reply within (\d+) hours and can see our chat\.",
     r"Maaf kijiye, main ise solve nahi kar paaya. Maine ise ek insaan ko bhej diya hai: ticket \1 (\2). Woh \3 ghante ke andar jawab denge aur hamari chat dekh sakte hain."),
    (r"I'm connecting you to a human, but I need you to log in first so the staff can reply to you\. Meanwhile you can call (\S+) or email (\S+)\.",
     r"Main aapko ek insaan se jod raha hoon, lekin pehle aapko login karna hoga taaki staff aapko jawab de sake. Tab tak aap \1 par call ya \2 par email kar sakte hain."),
    (r"I couldn't find a reliable answer to that in the college documents\. I can raise a ticket so the right department replies to you\.",
     "College documents me mujhe iska pakka jawab nahi mila. Main ek ticket bana sakta hoon taaki sahi department aapko jawab de."),
]
_COMPILED = [(re.compile(p), r) for p, r in RULES]

SUGGESTIONS = {
    "Show my attendance": "Meri attendance dikhao", "Upcoming placement drives": "Aane wali placement drives",
    "How do I get a bonafide certificate?": "Bonafide certificate kaise milega?", "Raise a ticket": "Ticket banao",
    "Show my marks": "Mere marks dikhao", "Today's timetable": "Aaj ka timetable", "Fee payment methods": "Fee payment ke tareeke",
    "Late fee fine": "Late fee fine kitna hai", "Raise a ticket for marks issue": "Marks issue ke liye ticket banao",
    "Which drives am I eligible for?": "Main kin drives ke liye eligible hoon?", "Check my ticket status": "Mere ticket ka status dekho",
    "Talk to a human": "Insaan se baat karo", "My placement applications": "Meri placement applications",
    "Show placement drives": "Placement drives dikhao", "How do I log in?": "Login kaise karun?",
}
LABELS = {"my attendance": "meri attendance", "my marks": "mere marks", "my fee dues": "meri baaki fee", "my timetable": "mera timetable",
          "my profile": "meri profile", "placement drives": "placement drives", "my placement eligibility": "meri placement eligibility",
          "apply to a drive": "drive me apply karna", "my applications": "meri applications", "placement statistics": "placement statistics",
          "raise a complaint ticket": "complaint ticket banana", "my ticket status": "mere ticket ka status",
          "talk to a human": "insaan se baat karna", "a college policy question": "college policy ka sawaal"}


def _sub(text: str) -> str:
    for pat, rep in _COMPILED:
        text = pat.sub(rep, text)
    return text


def localize(reply: str, suggestions: list[str], lang: str, agent: str = "", has_rule_match: list | None = None) -> tuple[str, list[str]]:
    if lang != "hinglish":
        return reply, suggestions
    out = reply
    if "I want to be sure I route this correctly" in out:           # clarification: translate the option labels too
        for en, hi in LABELS.items():
            out = out.replace(en, hi)
    out = _sub(out)
    if agent == "knowledge" and out == reply and not reply.startswith(("Kul", "Aap")):
        out = "College documents ke mutabiq (document ka text English me hai):\n" + reply
    sug = []
    for s in suggestions:
        if s in SUGGESTIONS:
            sug.append(SUGGESTIONS[s])
        elif s.startswith("Apply for "):
            sug.append(s[len("Apply for "):] + " ke liye apply karo")
        elif s.startswith("Raise a ticket: "):
            sug.append("Ticket banao: " + s[len("Raise a ticket: "):])
        else:
            sug.append(LABELS.get(s, s))
    return out, sug
