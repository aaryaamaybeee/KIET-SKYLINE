"""Train the intent classifier:  python -m ml.train_intent
TF-IDF (word + char n-grams) + Logistic Regression. Small, fast, CPU-only.
Evaluation is honest: groups of seed phrases are kept separate between train and test (no leakage)."""
import pickle
import sys
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import FeatureUnion, Pipeline

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.config import settings  # noqa: E402
from ml.intent_data import build_dataset  # noqa: E402
from ml.text import normalize  # noqa: E402


def make_pipeline() -> Pipeline:
    feats = FeatureUnion([
        ("word", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, preprocessor=normalize)),
        ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True, preprocessor=normalize)),
    ])
    return Pipeline([("f", feats), ("clf", LogisticRegression(C=20, max_iter=2000, class_weight="balanced"))])


def main(verbose: bool = True) -> float:
    rows = build_dataset()
    X = [r[0] for r in rows]
    y = [r[1] for r in rows]
    groups = [r[2] for r in rows]
    tr, te = next(GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=7).split(X, y, groups))
    pipe = make_pipeline().fit([X[i] for i in tr], [y[i] for i in tr])
    pred = pipe.predict([X[i] for i in te])
    acc = sum(p == y[i] for p, i in zip(pred, te)) / len(te)
    if verbose:
        print(f"Dataset: {len(rows)} rows | train {len(tr)} | held-out {len(te)}")
        print(classification_report([y[i] for i in te], pred, zero_division=0))
        print(f"Held-out accuracy (unseen phrases): {acc:.3f}")
    final = make_pipeline().fit(X, y)  # final model sab data par
    settings.MODEL_DIR.mkdir(parents=True, exist_ok=True)
    with open(settings.MODEL_DIR / "intent.pkl", "wb") as f:
        pickle.dump(final, f)
    if verbose:
        print("Saved ->", settings.MODEL_DIR / "intent.pkl")
    return acc


if __name__ == "__main__":
    main()
