# AI Use Disclosure

Cosmo Hacks 2026 asks every team to disclose how AI was used. This file is a
running, honest log. Commits written with AI help carry a
`Co-Authored-By: Claude` trailer, so `git log` shows exactly which ones.

## Tools

| Tool | Model | Used for |
| --- | --- | --- |
| Claude Code (claude.ai) | Claude Opus 5.5 | Planning, writing code and tests, reviewing, debugging |

The ML models used *inside* the product (sentence embeddings, clustering,
forecasting) are listed in the README; they are part of the product, not help
with building it.

## What I did vs. what AI did

- **Me (Ahesan):** chose the problem and theme fit, chose and approved the
  architecture, set requirements and priorities, reviewed and ran the code,
  collected and labelled the evaluation data, recorded the demo.
- **AI:** proposed the architecture and 4-week plan, wrote most of the Week 1
  code and tests from my requirements, and explained design trade-offs.

## Log

| Date (Dhaka) | Area | What AI did | How I checked it |
| --- | --- | --- | --- |
| Dec 20 | Planning | Brainstormed ideas, proposed CampusPulse Pro architecture and the 4-week roadmap | Picked the idea and scope myself |
| Dec 20 | Backend core | Wrote the data model, Alembic migration with Postgres row-level security, JWT auth and roles, report API, QR codes, Arq worker | 25 automated tests, end-to-end run in Docker Compose |
| Dec 20 | DevOps | Wrote Dockerfile, docker-compose.yml and GitHub Actions CI | Stack started locally; CI database bootstrap tested on a fresh Postgres |
| Dec 20 | Demo data | Wrote the demo seed script and its sample reports | Ran it twice against the local stack; test checks it is idempotent |
| Dec 20 | Evaluation data | Wrote the English/Bangla phrase bank and the generator for the **synthetic** labelled dataset (no real reports were available) | Read through the phrases; dataset is labelled synthetic in the README, `data/eval/README.md` and on `/eval` |
| Dec 20 | ML pipeline | Wrote embedding backends, duplicate rule, classifier, HDBSCAN clustering, the evaluation script and `/eval` page | Evaluation run on held-out data; tests for merging, urgency raising and clusters |
| Dec 20 | Backend depth | Wrote the SLA engine with escalation cron, Redis pub/sub events and WebSocket endpoint, migration 0002 | 35 automated tests, including SLA escalation and WebSocket role filtering |
| Dec 20 | Model selection | Compared hashing, MiniLM and e5-small embeddings; found and fixed a triage race and a wrong cross-category merge during a live run | Numbers in `data/eval/results.json` and on `/eval`; live run with 4 near-simultaneous QR reports |
