"""OPTIONAL accuracy upgrade (Colab ya laptop par chalao, internet chahiye model download ke liye).
    pip install sentence-transformers
    python -m ml.train_embedding_intent
Multilingual MiniLM embeddings + Logistic Regression -> Hinglish/paraphrase par TF-IDF se zyada robust.
Router isse auto-load karke TF-IDF model ke saath blend karta hai (50/50). NOTE: ye script us sandbox mein run nahi ho paayi
jahan baaki project test hua (HuggingFace blocked tha), isliye pehli baar apne machine par chala ke held-out accuracy dekh lena."""
import pickle
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sentence_transformers import SentenceTransformer  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import classification_report  # noqa: E402
from sklearn.model_selection import GroupShuffleSplit  # noqa: E402

from app.config import settings  # noqa: E402
from ml.intent_data import build_dataset  # noqa: E402

MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"

rows = build_dataset()
X, y, g = [r[0] for r in rows], [r[1] for r in rows], [r[2] for r in rows]
enc = SentenceTransformer(MODEL_NAME)
E = enc.encode(X, batch_size=64, show_progress_bar=True, normalize_embeddings=True)
tr, te = next(GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=7).split(E, y, g))
clf = LogisticRegression(C=10, max_iter=3000, class_weight="balanced").fit(E[tr], [y[i] for i in tr])
pred = clf.predict(E[te])
print(classification_report([y[i] for i in te], pred, zero_division=0))
final = LogisticRegression(C=10, max_iter=3000, class_weight="balanced").fit(E, y)
settings.MODEL_DIR.mkdir(parents=True, exist_ok=True)
with open(settings.MODEL_DIR / "intent_emb.pkl", "wb") as f:
    pickle.dump({"model_name": MODEL_NAME, "clf": final}, f)
print("saved intent_emb.pkl")
