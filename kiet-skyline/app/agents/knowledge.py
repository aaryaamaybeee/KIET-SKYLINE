"""Knowledge (RAG) Agent: college documents par grounded Q&A.
Retrieval: hybrid TF-IDF (word + char n-grams), Hinglish query expansion. Generation: optional free LLM, warna extractive.
Upgrade path: sentence-transformers + FAISS (README mein)."""
import re
from dataclasses import dataclass

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from .. import llm
from ..config import settings
from .base import Ctx, Result

HINGLISH_EXPAND = {
    "paise": "fee payment", "paisa": "fee payment", "fees": "fee fees", "chutti": "leave holiday", "chhutti": "leave holiday",
    "pariksha": "exam", "kitab": "book library", "kitaab": "book library", "naukri": "placement job", "wifi": "wifi internet",
    "kho": "lost duplicate", "gaya": "", "banwaye": "apply get", "milega": "get apply", "bharna": "fill submit pay",
    "bharte": "pay", "kab": "when date", "kahan": "where", "khulti": "timings open", "rules": "rules policy",
    "samay": "timings", "time": "timings", "revaluation": "revaluation re-evaluation", "noc": "noc internship",
    "bonafide": "bonafide certificate", "gym": "sports facilities", "chalu": "connect", "mess": "mess food",
}
STOP_EXTRA = {"tell", "please", "show", "want", "need", "know"}


@dataclass
class Chunk:
    doc: str
    title: str
    text: str
    demo: bool = False


def _expand(q: str) -> str:
    toks = re.findall(r"[a-z0-9]+", q.lower())
    extra = [HINGLISH_EXPAND[t] for t in toks if t in HINGLISH_EXPAND]
    keep = [t for t in toks if t not in STOP_EXTRA]
    return " ".join(keep + extra)


class KnowledgeAgent:
    name = "knowledge"

    def __init__(self):
        self.chunks: list[Chunk] = []
        self.reload()

    # ---------- indexing ----------
    def reload(self) -> int:
        chunks: list[Chunk] = []
        for path in sorted(settings.KB_DIR.glob("*.md")):
            full = path.read_text(encoding="utf-8")
            is_demo = "DEMO CONTENT" in full
            raw = re.sub(r"<!--.*?-->", "", full, flags=re.S)
            doc_title = (re.search(r"^#\s+(.+)$", raw, re.M) or [None, path.stem])[1].strip()
            for sec in re.split(r"^##\s+", raw, flags=re.M)[1:]:
                head, _, body = sec.partition("\n")
                body = body.strip()
                if body:
                    chunks.append(Chunk(doc_title, head.strip(), body, is_demo))
        self.chunks = chunks
        if not chunks:
            self.w = self.c = self.wm = self.cm = None
            return 0
        corpus = [f"{c.title}. {c.title}. {c.text}" for c in chunks]  # title ko double weight
        self.w = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english")
        self.c = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
        self.wm = self.w.fit_transform(corpus)
        self.cm = self.c.fit_transform(corpus)
        return len(chunks)

    # ---------- retrieval ----------
    def search(self, query: str, k: int | None = None) -> list[tuple[Chunk, float]]:
        if not self.chunks:
            return []
        q = _expand(query)
        sw = (self.wm @ self.w.transform([q]).T).toarray().ravel()
        sc = (self.cm @ self.c.transform([q]).T).toarray().ravel()
        score = 0.65 * sw + 0.35 * sc
        idx = np.argsort(-score)[: k or settings.RAG_TOP_K]
        return [(self.chunks[i], float(score[i])) for i in idx]

    # ---------- answer ----------
    def handle(self, ctx: Ctx) -> Result:
        hits = self.search(ctx.message)
        if not hits or hits[0][1] < settings.RAG_MIN_SCORE:
            return Result(
                reply=("I couldn't find a reliable answer to that in the college documents. "
                              "I can raise a ticket so the right department replies to you."),
                agent=self.name, confidence=round(hits[0][1] if hits else 0.0, 3), escalate=True,
                suggestions=[f"Raise a ticket: {ctx.message[:60]}", "Talk to a human"],
            )
        best, best_score = hits[0]
        conf = round(min(0.99, best_score / 0.45), 3)
        sources = [{"doc": c.doc, "section": c.title, "score": round(s, 3)} for c, s in hits if s >= settings.RAG_MIN_SCORE]
        answer = None
        if llm.available():
            context = "\n\n".join(f"[{c.doc} > {c.title}]\n{c.text}" for c, s in hits if s >= settings.RAG_MIN_SCORE)
            from .personas import persona_for
            from ..campus_api import active_prompt
            pid = persona_for("knowledge", [{"doc": c.doc} for c, _ in hits[:1]])
            custom = active_prompt(pid) if pid else None
            answer = llm.generate(
                (custom + " Be concise (max 5 sentences). Do not invent numbers or dates.") if custom else
                "You are a college helpdesk assistant. Answer ONLY from the provided context. If the context does not "
                "contain the answer, say you don't know. Be concise (max 5 sentences). Do not invent numbers or dates.",
                f"Reply language: English\n\nContext:\n{context}\n\nStudent question: {ctx.message}",
            )
        if not answer:
            answer = self._extractive(best)
        # related sections become follow-up suggestions
        if best.demo:
            answer += ("\n\nℹ️ Sample/demo policy data — please verify with the official KIET circular.")
        related = [c.title for c, s in hits[1:] if s >= settings.RAG_MIN_SCORE][:2]
        return Result(reply=answer, agent=self.name, confidence=conf, sources=sources,
                      data={"matched_section": f"{best.doc} > {best.title}", "demo_content": best.demo}, suggestions=related)

    @staticmethod
    def _extractive(chunk: Chunk, max_words: int = 90) -> str:
        words = chunk.text.split()
        text = " ".join(words[:max_words]) + (" …" if len(words) > max_words else "")
        return text


knowledge_agent = KnowledgeAgent()
