# Eight weeks at 15–20 hours/week

Follow phases in order. Each row builds on the previous one. Local progress is recorded below. External acceptance remains separate.

|Week / phase|Scope|Exit test and risk control|
|---|---|---|
|1 / 0|audit, architecture, API, CI|healthy and failed DB, clean container start|
|2 / 1–2|migrations, catalog, call transport|rollback, pricing, signed isolated sessions, live test number|
|3 / 3|speech and translation|audio replay and native evaluation by locale|
|4 / 4|matching and dialog|gold conversations, corrections and ambiguity, holdout report|
|5 / 5|Clover sandbox|one unpaid receipt after retries, staff review on timeout|
|6 / 5–6|kitchen and observability|operator checks actual display and aggregates|
|7 / 7|reliability|stress and outage evidence with frozen environment|
|8 / 7–8|AWS, documentation|TLS smoke, recovery drill, honest demo and audit|

Highest risks in order: wrong or duplicate ticket (confirmation and quarantine), invisible unpaid orders (merchant drill), misunderstanding speech (fallback and native testing), privacy (no recording by default), latency and cost (instrument first). No production cutover before all gates pass.

## Local milestones
- Audited main and defined metrics.
- Phase 0. Added Compose API, probes, redacted request logs and CI. Local tests passed. Hosted CI pending.
- Phase 1. Migrated up, down and up on PostgreSQL. Added JSON menu, quote validation and unpaid snapshots. Real menu and taxes pending.
- Phase 2. Signed POSTs, one-use stream binding and audio segmentation passed local replay and hangup tests. Twilio number and live signature check pending.
- Phase 3. Provider contracts, language cues and audio benchmark passed with mocks. Native speech, cost and translation quality unverified.
- Phase 4. Audio-to-order replay, eight isolated callers, edits and synthetic evaluation passed. No real holdout measurements.
- Phase 5. Sandbox adapter, allowlisted menu sync, worker, limited retries and lost-response review passed fixture tests. Merchant receipt and kitchen delivery pending.
- Phase 6. Added authenticated aggregate call and POS metrics and HTML dashboard. Tested access control and data minimization.
- Phase 7. Hardened containers, tested local Compose, linted CloudFormation and saved both load runs. Reproduction, soak and AWS deployment pending.
- Phase 8. Documented setup, demonstration, verification gates and final audit. Local suite passed. Live acceptance remains open.
