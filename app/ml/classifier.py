"""Category and urgency classifier on top of report embeddings.

Logistic regression is deliberately simple: with a few hundred labelled
reports a linear model on good multilingual embeddings beats anything deeper,
trains in under a second, and gives calibrated-enough probabilities for a
confidence score.
"""

from dataclasses import dataclass
from pathlib import Path

import joblib
import numpy as np
from sklearn.linear_model import LogisticRegression

URGENCY_ORDER = ["low", "medium", "high", "critical"]


@dataclass
class Prediction:
    category: str
    category_confidence: float
    urgency: str
    urgency_confidence: float


class TriageClassifier:
    def __init__(self, embedder_name: str):
        self.embedder_name = embedder_name
        self.category = LogisticRegression(max_iter=2000, alpha=0.25, class_weight="balanced")
        self.urgency = LogisticRegression(max_iter=2000, alpha=0.25, class_weight="balanced")

    def fit(self, x: np.ndarray, categories: list[str], urgencies: list[str]) -> "TriageClassifier":
        self.category.fit(x, categories)
        self.urgency.fit(x, urgencies)
        return self

    def predict(self, x: np.ndarray) -> list[Prediction]:
        cp, up = self.category.predict_proba(x), self.urgency.predict_proba(x)
        out = []
        for c, u in zip(cp, up, strict=True):
            ci, ui = int(np.argmax(c)), int(np.argmax(u))
            out.append(
                Prediction(
                    category=str(self.category.classes_[ci]),
                    category_confidence=float(c[ci]),
                    urgency=str(self.urgency.classes_[ui]),
                    urgency_confidence=float(u[ui]),
                )
            )
        return out

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, path)

    @staticmethod
    def load(path: Path) -> "TriageClassifier":
        return joblib.load(path)


def model_path(model_dir: str, embedder_name: str) -> Path:
    safe = embedder_name.replace("/", "__")
    return Path(model_dir) / f"triage-{safe}.joblib"
