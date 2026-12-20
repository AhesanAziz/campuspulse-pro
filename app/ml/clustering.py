"""Group open reports into themes ("water problems in Hall 1") with HDBSCAN.

HDBSCAN needs no preset number of clusters and labels outliers as noise
(-1), which suits a stream of reports where most themes are small.
"""

from collections import Counter
from dataclasses import dataclass

import numpy as np
from sklearn.cluster import HDBSCAN


@dataclass
class Cluster:
    label: int
    size: int
    member_ids: list[int]
    top_category: str | None
    sample_titles: list[str]


def cluster_labels(vectors: np.ndarray, min_cluster_size: int = 3) -> np.ndarray:
    if len(vectors) < min_cluster_size:
        return np.full(len(vectors), -1)
    # On unit vectors, euclidean distance is a monotone function of cosine.
    model = HDBSCAN(min_cluster_size=min_cluster_size, min_samples=1, metric="euclidean")
    return model.fit_predict(vectors)


def summarise(
    labels: np.ndarray, ids: list[int], titles: list[str], categories: list[str | None]
) -> list[Cluster]:
    clusters = []
    for label in sorted(set(labels.tolist()) - {-1}):
        idx = [i for i, lab in enumerate(labels) if lab == label]
        cats = Counter(c for c in (categories[i] for i in idx) if c)
        clusters.append(
            Cluster(
                label=int(label),
                size=len(idx),
                member_ids=[ids[i] for i in idx],
                top_category=cats.most_common(1)[0][0] if cats else None,
                sample_titles=[titles[i] for i in idx[:3]],
            )
        )
    return sorted(clusters, key=lambda c: -c.size)
