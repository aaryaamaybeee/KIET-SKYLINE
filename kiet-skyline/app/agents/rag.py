"""RAG agent: answers college queries from documents in data/docs/*.md.
Retrieval = TF-IDF (word + char n-grams, handles typos and Hinglish spellings). Free, offline, no GPU.
Generation = free-tier LLM if configured, otherwise returns the best matching passage (extractive)."""
import re

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .. import config, llm
from .base import Agent, Result

SYSTEM = (
    "You are KIET Skyline, a helpful college help-desk assistant. Answer ONLY using the CONTEXT. "
    "If the answer is not in the context, say you are not sure and suggest raising a helpdesk ticket. "
    "Be concise (max 5 sentences). Reply in the same language style as the student (English or Hinglish)."
)


def load_chunks() -> list[dict]:
    chunks = []
    for f in sorted(config.DOCS_DIR.glob("*.md")):
        text = f.read_text(encoding="utf-8")
        title_m = re.match(r"#\s+(.+)", text)
        title = title_m.group(1).strip() if title_m else f.stem
        for sec in re.split(r"\n(?=##\s)", text)[1:]:  # skip preamble before first '##'
            head, _, body = sec.partition("\n")
            head, body = head.lstrip("# ").strip(), body.strip()
            if not body:
                continue
            chunks.append({"source": f.name, "title": title, "heading": head, "text": body})
    return chunks


class RagAgent(Agent):
    name = "rag"

    def __init__(self):
        self.reload()

    def reload(self) -> int:
        self.chunks = load_chunks()
        self.word = self.char = None
        if self.chunks:
            corpus = [f"{c['title']} {c['heading']} {c['heading']} {c['text']}" for c in self.chunks]
            self.word = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english")
            self.char = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
            self.Xw, self.Xc = self.word.fit_transform(corpus), self.char.fit_transform(corpus)
        return len(self.chunks)

    def search(self, query: str, k: int = 3) -> list[dict]:
        if not self.chunks:
            return []
        sw = cosine_similarity(self.word.transform([query]), self.Xw)[0]
        sc = cosine_similarity(self.char.transform([query]), self.Xc)[0]
        score = 0.6 * sw + 0.4 * sc
        out = []
        for i in np.argsort(-score)[:k]:
            c = dict(self.chunks[i])
            c["score"] = round(float(score[i]), 3)
            out.append(c)
        return out

    def answer(self, query: str) -> dict:
        hits = self.search(query, 3)
        if not hits or hits[0]["score"] < config.RAG_MIN_SCORE:
            return {"answer": None, "sources": [], "confidence": hits[0]["score"] if hits else 0.0, "mode": "none"}
        context = "\n\n".join(f"[{h['title']} / {h['heading']}]\n{h['text']}" for h in hits)
        text = llm.generate(SYSTEM, f"CONTEXT:\n{context}\n\nQUESTION: {query}") if llm.available() else None
        mode = "llm" if text else "extractive"
        if not text:
            text = f"{hits[0]['heading']}: {hits[0]['text']}"[:700]
        return {
            "answer": text,
            "sources": [{"file": h["source"], "section": h["heading"], "score": h["score"]} for h in hits],
            "confidence": hits[0]["score"],
            "mode": mode,
        }

    def handle(self, intent, user, text, entities) -> Result:
        r = self.answer(text)
        if r["answer"] is None:
            return Result(
                "Iska pakka jawab mere documents me nahi mila. Kya main aapke liye helpdesk ticket bana doon?",
                {"sources": [], "confidence": r["confidence"]}, [{"type": "offer_ticket"}], suggest_ticket=True,
            )
        return Result(r["answer"], {"sources": r["sources"], "confidence": r["confidence"], "mode": r["mode"]})
