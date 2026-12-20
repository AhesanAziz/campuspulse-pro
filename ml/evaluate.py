"""Offline evaluation of the ML triage pipeline on the SYNTHETIC dataset.

    python -m ml.evaluate --backend hashing sentence-transformers

For each embedding backend it measures:

1. Duplicate detection. Reports are replayed in time order. Each new report
   is compared with earlier reports in the same building inside the time
   window, and the rule in app/ml/dedup.py decides whether it is a duplicate.
   A prediction is correct only if it links to a report of the same incident.
   Thresholds are tuned on a dev half of incidents and scored on the held-out
   test half.
2. Classification (category, urgency) with grouped 5-fold cross-validation,
   under two splits: by incident (phrasings seen in training) and by issue
   type (a whole kind of problem is never seen in training; much harder).
3. Clustering: HDBSCAN themes compared with the gold issue types
   (adjusted Rand index, normalised mutual information).

Results go to data/eval/results.json (served on the /eval page). It also
trains the final classifier on all rows and saves it under models/.
"""

import argparse
import hashlib
import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    adjusted_rand_score,
    f1_score,
    normalized_mutual_info_score,
)
from sklearn.model_selection import GroupKFold

from app.ml.classifier import TriageClassifier, model_path
from app.ml.clustering import cluster_labels
from app.ml.dedup import Candidate, DupThresholds, pick_duplicate
from app.ml.embeddings import make_embedder, report_text

DATA = Path("data/eval/synthetic_reports.jsonl")
OUT = Path("data/eval/results.json")
WINDOW = timedelta(hours=72)


def load() -> list[dict]:
    rows = [json.loads(line) for line in DATA.read_text(encoding="utf-8").splitlines()]
    for r in rows:
        r["ts"] = datetime.fromisoformat(r["created_at"])
    return rows


def split_of(incident: str) -> str:
    return "dev" if hashlib.md5(incident.encode()).digest()[0] % 2 == 0 else "test"


def candidate_lists(rows: list[dict], sims: np.ndarray) -> list[list[Candidate]]:
    out = []
    for i, r in enumerate(rows):
        cands = []
        for j in range(i):
            e = rows[j]
            if e["building"] == r["building"] and r["ts"] - e["ts"] <= WINDOW:
                cands.append(Candidate(j, float(sims[i, j]), e["location"] == r["location"]))
        out.append(cands)
    return out


def gold_duplicate(rows: list[dict], i: int) -> bool:
    r = rows[i]
    return any(
        rows[j]["incident"] == r["incident"] and r["ts"] - rows[j]["ts"] <= WINDOW for j in range(i)
    )


def dedup_scores(rows, cands, t: DupThresholds, subset: set[str]) -> dict:
    tp = fp = gold = cross_gold = cross_tp = 0
    for i, r in enumerate(rows):
        if split_of(r["incident"]) not in subset:
            continue
        is_gold = gold_duplicate(rows, i)
        gold += is_gold
        earlier_langs = {rows[j]["lang"] for j in range(i) if rows[j]["incident"] == r["incident"]}
        cross = is_gold and r["lang"] not in earlier_langs
        cross_gold += cross
        pick = pick_duplicate(cands[i], t)
        if pick is None:
            continue
        if rows[pick.report_id]["incident"] == r["incident"]:
            tp += 1
            cross_tp += cross
        else:
            fp += 1
    p = tp / (tp + fp) if tp + fp else 0.0
    rc = tp / gold if gold else 0.0
    f1 = 2 * p * rc / (p + rc) if p + rc else 0.0
    return {
        "precision": round(p, 3),
        "recall": round(rc, 3),
        "f1": round(f1, 3),
        "true_positives": tp,
        "false_positives": fp,
        "gold_duplicates": gold,
        "cross_lingual_recall": round(cross_tp / cross_gold, 3) if cross_gold else None,
        "cross_lingual_gold": cross_gold,
    }


def tune(rows, cands) -> tuple[DupThresholds, dict]:
    best, best_key = None, (-1.0, -1.0)
    grid_loc = np.arange(0.20, 0.96, 0.025)
    grid_bld = np.arange(0.60, 1.001, 0.025)
    for tl in grid_loc:
        for tb in grid_bld:
            t = DupThresholds(round(float(tl), 3), round(float(tb), 3))
            s = dedup_scores(rows, cands, t, {"dev"})
            key = (s["f1"], s["precision"])
            if key > best_key:
                best, best_key = t, key
    return best, dedup_scores(rows, cands, best, {"dev"})


def classify_cv(x, rows, groups_key: str) -> dict:
    cats = np.array([r["category"] for r in rows])
    urgs = np.array([r["urgency"] for r in rows])
    groups = [r[groups_key] for r in rows]
    pred_c, pred_u = np.empty_like(cats), np.empty_like(urgs)
    for train, test in GroupKFold(n_splits=5).split(x, cats, groups):
        clf = TriageClassifier("cv").fit(x[train], list(cats[train]), list(urgs[train]))
        preds = clf.predict(x[test])
        pred_c[test] = [p.category for p in preds]
        pred_u[test] = [p.urgency for p in preds]
    langs = np.array([r["lang"] for r in rows])
    by_lang = {
        lang: round(float(accuracy_score(cats[langs == lang], pred_c[langs == lang])), 3)
        for lang in ("en", "bn")
    }
    return {
        "category_accuracy": round(float(accuracy_score(cats, pred_c)), 3),
        "category_macro_f1": round(float(f1_score(cats, pred_c, average="macro")), 3),
        "category_accuracy_by_language": by_lang,
        "urgency_accuracy": round(float(accuracy_score(urgs, pred_u)), 3),
        "urgency_macro_f1": round(float(f1_score(urgs, pred_u, average="macro")), 3),
    }


def clustering_scores(x, rows) -> dict:
    labels = cluster_labels(x, min_cluster_size=3)
    gold = [r["issue"] for r in rows]
    clustered = labels != -1
    return {
        "clusters_found": int(len(set(labels.tolist()) - {-1})),
        "gold_issue_types": len(set(gold)),
        "noise_fraction": round(float(1 - clustered.mean()), 3),
        "adjusted_rand_index": round(float(adjusted_rand_score(gold, labels)), 3),
        "nmi": round(float(normalized_mutual_info_score(gold, labels)), 3),
    }


def evaluate_backend(backend: str, rows: list[dict], model_dir: str) -> dict:
    embedder = make_embedder(backend)
    t0 = time.perf_counter()
    x = embedder.encode([report_text(r["title"], r["description"]) for r in rows])
    embed_ms = (time.perf_counter() - t0) * 1000 / len(rows)
    cands = candidate_lists(rows, x @ x.T)
    thresholds, dev = tune(rows, cands)
    test = dedup_scores(rows, cands, thresholds, {"test"})

    final = TriageClassifier(embedder.name).fit(
        x, [r["category"] for r in rows], [r["urgency"] for r in rows]
    )
    final.save(model_path(model_dir, embedder.name))

    return {
        "embedder": embedder.name,
        "embed_ms_per_report": round(embed_ms, 2),
        "duplicate_detection": {
            "thresholds": {
                "same_location": thresholds.same_location,
                "same_building": thresholds.same_building,
            },
            "dev": dev,
            "test": test,
        },
        "classification": {
            "split_by_incident": classify_cv(x, rows, "incident"),
            "split_by_issue_type": classify_cv(x, rows, "issue"),
        },
        "clustering": clustering_scores(x, rows),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", nargs="+", default=["hashing", "sentence-transformers"])
    ap.add_argument("--model-dir", default="models")
    args = ap.parse_args()
    rows = load()
    results = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "dataset": {
            "synthetic": True,
            "note": "Synthetic reports generated from a hand-written phrase bank; "
            "scores are an optimistic upper bound for real data.",
            "reports": len(rows),
            "incidents": len({r["incident"] for r in rows}),
            "languages": {lang: sum(r["lang"] == lang for r in rows) for lang in ("en", "bn")},
            "dev_incidents": len({r["incident"] for r in rows if split_of(r["incident"]) == "dev"}),
        },
        "backends": {},
    }
    for backend in args.backend:
        print(f"evaluating {backend} ...")
        results["backends"][backend] = evaluate_backend(backend, rows, args.model_dir)
        print(json.dumps(results["backends"][backend], indent=2))
    OUT.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
