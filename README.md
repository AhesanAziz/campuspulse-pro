# CampusPulse Pro

**Cosmo Hacks 2026 · Theme: Tech for Student and Community Life**

Students see the same broken fan, leaking tap or dead Wi-Fi point every day,
but reports get lost in group chats and nobody knows if anyone is fixing them.
CampusPulse Pro lets anyone report a problem by scanning a QR code on the spot,
groups duplicate reports automatically, and holds maintenance teams to
service-level deadlines, across many campuses or hostels at once.

> Status: Week 2 of 4 (ML triage, SLAs, live updates). See the roadmap below.

## Architecture

```
 phone ──scan QR──▶ FastAPI (REST, JWT, RBAC) ─────────▶ PostgreSQL 16 + pgvector
   ▲                    │        ▲                        (row-level security per tenant,
   │ WebSocket          │enqueue │ pub/sub                 HNSW index on embeddings)
   └────────────────────┼────────┴── Redis ◀── publish ──┐
                        ▼                                 │
              Arq worker: embed → classify → SLA deadline → dedup (vector search)
              cron every minute: SLA breach → escalate to supervisor, then admin
```

- **Multi-tenant:** every campus is a tenant. Each tenant-owned table has a
  Postgres row-level security policy, and every request runs in a transaction
  scoped with `SET LOCAL app.tenant_id`. A forgotten `WHERE` clause still cannot
  leak another campus's data; the test suite proves it against the database.
- **Roles:** `student < staff < supervisor < admin`, enforced with FastAPI
  dependencies. Students see only their own reports.
- **Report workflow:** an explicit state machine
  (`open → acknowledged → in_progress → resolved → closed`, plus `duplicate`)
  with an append-only audit log of every change.
- **QR reporting:** each location has a printable QR code (PNG or SVG). Scanning
  it opens a report form for that exact spot, no login needed.
- **Background jobs:** report creation enqueues an Arq job, so ML work never
  slows down the request.

### ML triage (runs in the worker for every report)

1. **Embedding:** `intfloat/multilingual-e5-small` (384-d, 100 languages
   including Bangla), stored in pgvector with an HNSW cosine index. It beat
   `paraphrase-multilingual-MiniLM-L12-v2` on every metric below.
2. **Classification:** logistic regression on the embeddings predicts category
   and urgency. It fills a blank category and *raises* urgency when confident
   (a "low" report about exposed live wires becomes "critical").
3. **SLA deadline:** from the tenant's policy for that urgency/category.
4. **Duplicate detection:** nearest earlier reports in the same building within
   72 h. A match in the same room needs less similarity than one elsewhere in the
   building, and only reports of the same predicted category can merge (so
   "exposed wire by the sink" never disappears into "tap leaking"). Duplicates
   fold into the original issue, which keeps a report count and takes the
   highest urgency. Staff can undo a merge. A per-tenant Postgres advisory lock
   serialises triage so two near-simultaneous reports always see each other.
5. **Live update:** the result is broadcast over WebSockets.

`GET /analytics/clusters` groups recent reports into recurring themes with
HDBSCAN, and `GET /reports/{id}/similar` shows nearest neighbours for manual
merging.

### SLA engine

Admins set deadlines per urgency (optionally per category) at
`PUT /sla-policies`. A cron job checks every minute: past the deadline a report
escalates to level 1 (supervisors alerted), past 150% of its window to level 2
(admins alerted). Each step is in the audit log and pushed live.

### Evaluation (`/eval`)

`python -m ml.evaluate` measures the pipeline and writes
`data/eval/results.json`, shown at **`/eval`**:

- duplicate detection precision / recall / F1, with thresholds tuned on a dev
  half of incidents and scored on a held-out test half, plus cross-lingual
  (English ↔ Bangla) recall;
- classification accuracy and macro-F1 with grouped cross-validation, both on
  seen problem types and on entirely unseen ones;
- clustering agreement with the gold problem types (ARI, NMI).

It compares two multilingual models with a character n-gram hashing
baseline, which needs no download and is what tests and CI use.

| Held-out test set (synthetic) | hashing baseline | MiniLM-L12 | **e5-small** |
| --- | --- | --- | --- |
| Duplicate F1 | 0.603 | 0.695 | **0.780** |
| Duplicate precision / recall | 0.70 / 0.53 | 0.71 / 0.68 | **0.80 / 0.76** |
| English ↔ Bangla duplicate recall | 0.04 | 0.40 | **0.44** |
| Category accuracy, seen problem types | 0.87 | 0.85 | **0.91** |
| Category accuracy, Bangla only | 0.90 | 0.73 | **0.91** |
| Category accuracy, unseen problem types | 0.14 | 0.38 | **0.48** |
| Clustering NMI vs. gold problem types | 0.73 | 0.66 | **0.77** |

Honest caveats: cross-lingual duplicates are still missed more than half the
time, and categories for problem types never seen in training are right less
than half the time. The category guard lifted e5-small's duplicate F1 from
0.69 to 0.78.

> **The evaluation data is synthetic.** There was no real complaint data at
> build time, so `data/eval/synthetic_reports.jsonl` (235 reports, 133 English /
> 102 Bangla, 90 incidents) is generated from a hand-written phrase bank. Scores
> on it are an optimistic upper bound. See [data/eval/README.md](data/eval/README.md).

## Run it

```bash
docker compose up --build
open http://localhost:8000/docs
```

## Develop

```bash
docker compose up -d db redis
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev,ml]"      # drop ",ml" and set EMBEDDING_BACKEND=hashing to skip PyTorch
alembic upgrade head
uvicorn app.main:app --reload
pytest
python -m scripts.seed_demo   # demo campus: <role>@demo-uni.edu / demo-pass-123
python -m ml.evaluate         # writes data/eval/results.json for /eval
```

## API overview (`/api/v1`)

| Method | Path | Who |
| --- | --- | --- |
| POST | `/auth/tenants` | anyone (creates a campus and its admin) |
| POST | `/auth/signup` | students |
| POST | `/auth/token` | everyone (OAuth2 password flow + `tenant_slug`) |
| POST/GET | `/users` | admin / staff |
| POST/GET | `/buildings`, `/buildings/{id}/locations` | admin / any user |
| GET | `/locations/{id}/qr?fmt=png\|svg` | admin |
| GET/POST | `/public/locations/{qr_token}[/reports]` | anyone with the QR |
| POST/GET | `/reports`, `/reports/{id}` | students (own) / staff (all) |
| PATCH | `/reports/{id}/status` | staff |
| PATCH | `/reports/{id}/assignee` | supervisor |
| GET | `/reports/{id}/similar` | staff |
| GET | `/analytics/clusters?days=30` | staff |
| GET/PUT | `/sla-policies` | staff / admin |
| WS | `/ws?token=<JWT>` | everyone (students get only their own reports) |
| GET | `/eval`, `/api/v1/eval/results` | anyone |

## Roadmap

- [x] **Week 1:** multi-tenant data model, RLS, JWT + roles, report API, QR codes, worker, Docker, CI
- [x] **Week 2:** multilingual embeddings in pgvector, duplicate detection, HDBSCAN clusters,
      classifier, evaluation page (precision/recall/F1), SLA engine with escalations, WebSockets
- [ ] **Week 3:** live board, admin dashboard, offline-first PWA, forecasting, staging deploy
- [ ] **Week 4:** load and integration tests, docs, demo video, submission

## Team

- Ahesan ([@AhesanAziz](https://github.com/AhesanAziz))

## AI use

See [AI_USAGE.md](AI_USAGE.md).
