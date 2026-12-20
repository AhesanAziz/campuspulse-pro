from app.ml.dedup import Candidate, DupThresholds, pick_duplicate

T = DupThresholds(same_location=0.8, same_building=0.9)


def test_prefers_same_room():
    picked = pick_duplicate([Candidate(1, 0.95, False), Candidate(2, 0.82, True)], T)
    assert picked.report_id == 2


def test_other_room_needs_higher_similarity():
    assert pick_duplicate([Candidate(1, 0.85, False)], T) is None
    assert pick_duplicate([Candidate(1, 0.91, False)], T).report_id == 1


def test_never_merges_across_categories():
    # e.g. "exposed wire by the sink" vs "tap leaking": similar words, different problem
    assert pick_duplicate([Candidate(1, 0.99, True, same_category=False)], T) is None
