# Asanka-AI
**Multilingual AI-Powered Telephone Ordering System**
*From conversation to kitchen.*

Asanka Delight needs a way to answer pickup calls while staff serve people at the counter. This project connects a telephone conversation to a validated, unpaid order. The cashier handles payment.

**Current status** — working local simulation, sandbox adapters and deployment template. No live phone, six-language accuracy, real merchant submission, kitchen routing or cloud deployment has been verified. The committed menu is illustrative. Start with the [requirements audit](docs/REQUIREMENTS_AUDIT.md).

## Local demonstration

Requires Docker Compose with ports 5433 and 8000 free. Use a fresh project directory. This generates a local password, starts the API, worker and Postgres, then loads a sample menu. The seed replaces the active catalog in this database.

```sh
python3 - <<'PY'
from pathlib import Path
import secrets
with Path(".env").open("x") as f:
    f.write(Path(".env.example").read_text().replace("change_me", secrets.token_hex(24)))
Path(".env").chmod(0o600)
PY
docker compose up --build -d --wait
curl -fsS http://localhost:8000/ready
docker compose exec api python -m app.services.orders menu.example.json
docker compose exec api python -m app.demo
```

On later runs reuse .env and the database volume. Use `docker compose down` to stop. The demo uses scripted transcripts and simulated receipts. Mock audio is silence. Use [the walkthrough](docs/DEMO.md) for the signed audio test. Configure [external verification](docs/VERIFY.md) before any real call. Keep production orders disabled.

## Design

```mermaid
flowchart LR
  A[Caller] <--> B[Twilio]
  B <--> C[FastAPI and media stream]
  C <--> D[Speech and translation]
  D <--> E[Dialog and menu matching]
  E -->|explicit confirmation| F[(PostgreSQL)]
  F --> G[Submission worker]
  G --> H[Clover sandbox]
  H -. merchant verification .-> I[Kitchen]
```

One API handles signed webhooks and isolated call sessions. SpeechRecognition delegates to Google Cloud Speech-to-Text for English, French and Spanish. Google Translate and Google TTS handle the return path. Khaya covers the planned Twi, Ga and Ewe routes. Constrained parsing supports approved menu choices, sizes, preparation options and corrections. An uncertain POS response goes to staff review. No card or payment API exists.

|Path|Start here for|
|---|---|
|backend/app/api and core|request handling, probes, settings and database sessions|
|backend/app/models, schemas and migrations|relational constraints, order snapshots and menu contract|
|backend/app/services|audio, translation, dialog, pricing and POS adapters|
|backend/app/worker.py|claim, submit, reconcile and inspect|
|backend/tests, tools and load|regressions, evaluation and local Locust harness|
|infra/stack.yml|AWS sandbox resources|

## Evidence and operations

- [Base repository audit](docs/AUDIT.md), [architecture](docs/ARCHITECTURE.md), [decisions](docs/DECISIONS.md) and [API](docs/API.md)
- [Testing](docs/TESTING.md), [measurement definitions](docs/METRICS.md), [labeling](docs/TESTSET.md) and [load evidence](docs/LOAD.md)
- [Runbook](docs/RUNBOOK.md), [illustrative cost](docs/COST.md), [roadmap](ROADMAP.md) and [phase log](PROGRESS.md)

Local tests use Python 3.14 and PostgreSQL. The latest local run passed 59 tests with 90% statement coverage of app. The second one-minute local load run reached 110 active carts and 59 ms aggregate p95 with external providers mocked. The initial run missed the close endpoint target. Reproduce both before using performance figures publicly.
