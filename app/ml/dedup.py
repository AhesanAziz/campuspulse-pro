"""Duplicate decision rule, shared by the live worker and the offline evaluation."""

from dataclasses import dataclass


@dataclass(frozen=True)
class DupThresholds:
    same_location: float
    same_building: float


def is_duplicate(similarity: float, same_location: bool, t: DupThresholds) -> bool:
    """Same room needs moderate similarity; elsewhere in the building needs a lot.

    Two "fan not working" reports from Room 204 are almost surely one problem.
    The same words from Room 315 are usually a different fan.
    """
    return similarity >= (t.same_location if same_location else t.same_building)


@dataclass(frozen=True)
class Candidate:
    report_id: int
    similarity: float
    same_location: bool
    same_category: bool = True


def pick_duplicate(candidates: list[Candidate], t: DupThresholds) -> Candidate | None:
    """Best qualifying earlier report: prefer the same room, then the building.

    Only reports of the same (predicted) category can merge: "exposed wire by
    the sink" can read a lot like "tap leaking" to an embedding model, and a
    wrong auto-merge hides a safety issue, which is worse than a missed one.
    """
    for same_location in (True, False):
        pool = [c for c in candidates if c.same_location == same_location and c.same_category]
        if pool:
            best = max(pool, key=lambda c: c.similarity)
            if is_duplicate(best.similarity, same_location, t):
                return best
    return None
