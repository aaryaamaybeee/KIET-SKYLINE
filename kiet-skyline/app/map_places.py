"""Location answers for the places drawn on the website's campus map. Positions are illustrative; edit as needed."""
import re

ASK = re.compile(r"\b(where|location|locate|reach|way to|tell me about|kahan|kaha|kidhar)\b", re.I)
PLACES = [
    (r"block[ -]*a\b|admin tower", "Block A · Admin Tower", "Administrative offices and student service counters. Seedha main gate se upar, campus ke far end par."),
    (r"block[ -]*b\b", "Block B · ECE", "Electronics and Communication Engineering. Far left, Block A ke paas."),
    (r"block[ -]*c\b", "Block C · CSE", "Computer Science and Engineering. Main path ke left, campus ke beech mein."),
    (r"block[ -]*d\b", "Block D · ELCE, EEE", "Electrical and Electronics departments. Campus ki left side."),
    (r"block[ -]*e\b", "Block E · CS", "Computer Science department. Left side, playground ke upar."),
    (r"block[ -]*g\b", "Block G · IT, CSIT, Data Security", "IT, CSIT and Data Security. Main path ke right."),
    (r"block[ -]*h\b", "Block H · AI, ML, DS", "AI, Machine Learning and Data Science. Campus ki right side."),
    (r"ksop|pharmacy", "KSOP · Pharmacy", "KIET School of Pharmacy. Far right corner."),
    (r"management block", "Management Block", "Management studies. Library ke right."),
    (r"crpc|placement cell", "Placement Cell · CRPC", "Training and placement drives. Far end, Block A ke left."),
    (r"playground", "Playground", "Sports ground and running track. Main gate ke left."),
    (r"\bmpc\b", "MPC", "Events and seminars. Main path par, campus ke beech mein."),
    (r"tech and non[ -]?tech|\bclubs\b", "Tech and Non-Tech Clubs", "Student clubs. MPC ke right."),
    (r"central library", "Central Library", "Reading halls, book lending and digital resources. Main path se upar, thoda right."),
    (r"\bhostels\b", "Hostels", "Student residences with warden offices. Main gate ke right."),
    (r"main gate", "Main Gate", "Main entrance and security desk. Campus ke front par."),
]


def find_place(text: str) -> str | None:
    if not ASK.search(text):
        return None
    for pattern, name, about in PLACES:
        if re.search(pattern, text, re.I):
            return f"{name}: {about}\n\nCampus Map page par isse select karke main gate se raasta dekh sakte ho (layout illustrative hai)."
    return None
