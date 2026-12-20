"""Load (or train on first use) the classifier that matches the active embedder."""

import json
import logging
from functools import lru_cache
from pathlib import Path

from app.core.config import get_settings
from app.ml.classifier import TriageClassifier, model_path
from app.ml.embeddings import get_embedder, report_text

log = logging.getLogger(__name__)
TRAINING_DATA = Path("data/eval/synthetic_reports.jsonl")


def train_default(embedder) -> TriageClassifier:
    rows = [json.loads(x) for x in TRAINING_DATA.read_text(encoding="utf-8").splitlines()]
    x = embedder.encode([report_text(r["title"], r["description"]) for r in rows])
    return TriageClassifier(embedder.name).fit(
        x, [r["category"] for r in rows], [r["urgency"] for r in rows]
    )


@lru_cache
def get_classifier() -> TriageClassifier:
    embedder = get_embedder()
    path = model_path(get_settings().model_dir, embedder.name)
    if path.exists():
        clf = TriageClassifier.load(path)
        if clf.embedder_name == embedder.name:
            return clf
    log.warning("no trained classifier at %s, training on the synthetic dataset", path)
    clf = train_default(embedder)
    try:
        clf.save(path)
    except OSError:
        log.warning("could not cache classifier at %s", path)
    return clf
