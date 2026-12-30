import re


def normalize(text: str) -> str:
    t = text.lower()
    t = re.sub(r"[^a-z0-9\s\-]", " ", t)
    return re.sub(r"\s+", " ", t).strip()
