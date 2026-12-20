"""Generate the SYNTHETIC labelled evaluation dataset.

    python -m ml.make_dataset            # writes data/eval/synthetic_reports.jsonl

Each row is one fake student report with gold labels:
  incident  - reports sharing this id describe the same real-world problem at
              the same spot (the ground truth for duplicate detection)
  issue     - the kind of problem (ground truth for clustering themes)
  category / urgency - ground truth for the classifier

Deliberate hard cases: the same issue at two different rooms is two incidents
(not duplicates), reports mix English and Bangla, and some are lower-cased,
terse or have typos. The output is deterministic for a given seed.
"""

import json
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path

from ml.phrasebank import PHRASEBANK

OUT = Path("data/eval/synthetic_reports.jsonl")

# (building, location, kind)
LOCATIONS = [
    ("LIB", "Ground floor reading room", "room"),
    ("LIB", "2nd floor washroom", "washroom"),
    ("H1", "Room 204", "dorm"),
    ("H1", "Room 315", "dorm"),
    ("H1", "Common room", "room"),
    ("H1", "3rd floor washroom", "washroom"),
    ("H1", "Kitchen", "kitchen"),
    ("CSE", "Lab 301", "lab"),
    ("CSE", "Lab 302", "lab"),
    ("CSE", "Lecture hall A", "room"),
    ("CSE", "Ground floor washroom", "washroom"),
    ("ADM", "Main corridor", "corridor"),
]

ANY = {"room", "dorm", "lab", "washroom", "kitchen", "corridor"}
WHERE = {
    "tap_leak": {"washroom", "kitchen"},
    "toilet_clog": {"washroom"},
    "no_water": {"washroom", "kitchen"},
    "pipe_burst": {"washroom", "kitchen", "corridor"},
    "ac_not_cooling": {"room", "lab"},
    "ac_leak": {"room", "lab"},
    "pc_not_booting": {"lab"},
    "projector_issue": {"room", "lab"},
    "printer_issue": {"room", "lab"},
    "door_lock": {"washroom", "dorm"},
    "bed_broken": {"dorm"},
    "dirty_washroom": {"washroom"},
    "pests": {"kitchen", "dorm"},
    "fire_extinguisher": {"corridor", "lab"},
    "lift_stuck": {"corridor"},
    "wifi_slow": {"room", "dorm", "lab"},
    "wifi_down": {"room", "dorm", "lab"},
}

SUFFIX_EN = ["", "", "", " Please fix asap.", " pls fix", " Still not fixed.", " Reported twice."]
SUFFIX_BN = ["", "", " দ্রুত ঠিক করুন।", " প্লিজ ঠিক করে দিন", " এখনো ঠিক হয়নি।"]


def _typo(text: str, rng: random.Random) -> str:
    if len(text) < 8:
        return text
    i = rng.randrange(1, len(text) - 2)
    return text[:i] + text[i + 1] + text[i] + text[i + 2 :]


def _vary(title: str, desc: str, lang: str, location: str, rng: random.Random) -> tuple[str, str]:
    if rng.random() < 0.3:
        desc = f"{desc} ({location})" if rng.random() < 0.5 else f"{location}: {desc}"
    desc += rng.choice(SUFFIX_EN if lang == "en" else SUFFIX_BN)
    if lang == "en":
        if rng.random() < 0.25:
            title, desc = title.lower(), desc.lower()
        if rng.random() < 0.2:
            desc = _typo(desc, rng)
    return title, desc


def generate(seed: int = 7, incidents: int = 90) -> list[dict]:
    rng = random.Random(seed)
    start = datetime(2026, 11, 1, tzinfo=UTC)
    rows: list[dict] = []
    issues = sorted(PHRASEBANK)
    for n in range(incidents):
        issue = issues[n % len(issues)] if n < len(issues) else rng.choice(issues)
        category, urgency, phrases = PHRASEBANK[issue]
        allowed = [loc for loc in LOCATIONS if loc[2] in WHERE.get(issue, ANY)]
        building, location, _ = rng.choice(allowed)
        size = rng.choices([1, 2, 3, 4, 5, 6], weights=[30, 22, 20, 14, 9, 5])[0]
        t0 = start + timedelta(hours=rng.randint(0, 24 * 28))
        picks = rng.sample(phrases, k=min(size, len(phrases)))
        picks += rng.choices(phrases, k=size - len(picks))
        for k, (title, desc, lang) in enumerate(picks):
            title, desc = _vary(title, desc, lang, location, rng)
            rows.append(
                {
                    "incident": f"inc-{n:03d}",
                    "issue": issue,
                    "category": category,
                    "urgency": urgency,
                    "building": building,
                    "location": location,
                    "lang": lang,
                    "title": title,
                    "description": desc,
                    "created_at": (t0 + timedelta(minutes=k * rng.randint(5, 240))).isoformat(),
                }
            )
    rows.sort(key=lambda r: r["created_at"])
    for i, row in enumerate(rows):
        row["id"] = i + 1
    return rows


def main() -> None:
    rows = generate()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    langs = {lang: sum(r["lang"] == lang for r in rows) for lang in ("en", "bn")}
    incidents = len({r["incident"] for r in rows})
    print(f"wrote {len(rows)} synthetic reports, {incidents} incidents, {langs} -> {OUT}")


if __name__ == "__main__":
    main()
