# Requirements and phase log

Verified means direct evidence for that specific claim. Built means implementation exists with acceptance work outstanding. See ROADMAP.md for dependencies and live gates.

| ID | Requirement | Status | Module | Evidence or required check |
|---|---|---|---|---|
| R1 | voice ordering | built | voice/dialog | audio workflow |
| R2 | phone orders | built | voice | real call |
| R3 | six languages | built | speech | native review × 6 |
| R4 | Clover submission | built | clover | sandbox receipt and kitchen |
| R5 | Twilio | built | webhook | signed call |
| R6 | SpeechRecognition | built | speech | Google Cloud audio |
| R7 | Google Translate | built | translate | live round trip |
| R8 | 92% intent | built | evaluation | frozen real report |
| R9 | 500+ interactions | built | labeling | unique held-out count |
| R10 | FastAPI | verified | app.main | original test_health.py |
| R11 | PostgreSQL persistence | verified | models | migration and rollback |
| R12 | 100+ sessions | verified | local Locust | docs/LOAD.md, both runs |
| R13 | p95 under 300 ms | verified | local Locust only | docs/LOAD.md, repeat only. Baseline missed |

## Audit
Original health tests passed. Keep pool and config. No original integrations to certify.

## Phase 0
Added Compose API, probes, redacted request logs and CI. Local tests passed. Hosted CI pending.

## Phase 1
Migrated up, down and up on PostgreSQL. Added JSON menu, quote validation and unpaid snapshots. Real menu and taxes pending.

## Phase 2
Signed POSTs, one-use stream binding and audio segmentation passed local replay and hangup tests. Twilio number and live signature check pending.

## Phase 3
Provider contracts, language cues and audio benchmark passed with mocks. Native speech, cost and translation quality unverified.

## Phase 4
Audio-to-order replay, eight isolated callers, edits and synthetic evaluation passed. No real holdout measurements.

## Phase 5
Sandbox adapter, allowlisted menu sync, worker, limited retries and lost-response review passed fixture tests. Merchant receipt and kitchen delivery pending.

## Phase 6
Added authenticated aggregate call and POS metrics and HTML dashboard. Tested access control and data minimization.

## Phase 7
Hardened containers, tested local Compose, linted CloudFormation and saved both load runs. Reproduction, soak and AWS deployment pending.

The R8 and R9 built status covers the measurement tools only. No real accuracy or sample-count claim is verified. R12 and R13 refer strictly to the local API harness. See docs/REQUIREMENTS_AUDIT.md for per-claim evidence and pending checks.

## Phase 8
Documented setup, demonstration, verification gates and final audit. Local suite passed. Live acceptance remains open.

## PR #1 review

- Kept sold-out names in matching so similar available dishes cannot silently replace them. Excluded unavailable items from menu readback. Identical lines now combine for edits, while distinct modifiers stay separate. Added clarification for ambiguous item and modifier names.
- Cleared partial speech on keypad input. A conflicting Clover receipt now sends the affected order to staff review without retrying the submission or stopping the worker.
- Added nine regression tests. Local PostgreSQL, Alembic drift check, Ruff and 59 pytest cases passed with 90% application statement coverage. Both original GitHub Actions runs passed. Live verification gates remain open.
