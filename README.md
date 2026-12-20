# CampusPulse Pro

**Cosmo Hacks 2026 · Theme: Tech for Student and Community Life**

Students see the same broken fan, leaking tap or dead Wi-Fi point every day,
but reports get lost in group chats and nobody knows if anyone is fixing them.
CampusPulse Pro lets anyone report a problem by scanning a QR code on the spot,
groups duplicate reports automatically, and holds maintenance teams to
service-level deadlines, across many campuses or hostels at once.

> Status: Week 1 of 4 (backend core). See the roadmap below.

## Architecture

```
 phone ──scan QR──▶ FastAPI (REST, JWT, RBAC) ──▶ PostgreSQL 16 + pgvector
                         │                          (row-level security per tenant)
                         └─ enqueue ─▶ Redis ─▶ Arq worker (ML triage, SLA timers)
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

## Run it

```bash
docker compose up --build
open http://localhost:8000/docs
```

## Develop

```bash
docker compose up -d db redis
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload
pytest
python -m scripts.seed_demo   # demo campus: <role>@demo-uni.edu / demo-pass-123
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

## Roadmap

- [x] **Week 1:** multi-tenant data model, RLS, JWT + roles, report API, QR codes, worker, Docker, CI
- [ ] **Week 2:** multilingual embeddings in pgvector, duplicate detection, HDBSCAN clusters,
      classifier, evaluation page (precision/recall/F1), SLA engine with escalations, WebSockets
- [ ] **Week 3:** live board, admin dashboard, offline-first PWA, forecasting, staging deploy
- [ ] **Week 4:** load and integration tests, docs, demo video, submission

## Team

- Ahesan ([@AhesanAziz](https://github.com/AhesanAziz))

## AI use

See [AI_USAGE.md](AI_USAGE.md).
