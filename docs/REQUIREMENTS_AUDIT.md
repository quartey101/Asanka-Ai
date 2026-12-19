# Release assessment

**Hold restaurant rollout.** The local workflow is reproducible. The live MVP requires the real pickup menu and tax rules, consented speakers, provider credentials, merchant sandbox observations and a kitchen acceptance test. No payment processing, production POS endpoint, custom kitchen dashboard or live recording storage was added.

|Requirement|Evidence and remaining gate|
|---|---|
|R1 Voice ordering|test_audio_order sends signed socket traffic with fake recognition through database confirmation. Needs real speech.|
|R2 Phone calls|test_signed_replay_and_hangup, test_socket and test_bad_upgrade_and_rebind. Requires actual PSTN call and transfer.|
|R3 Six languages|Six routes and mock fixtures. Spoken selection uses cues after initial English ASR. Mixed-language aliases are limited. Native reviewers must test translation, TTS and switching.|
|R4 Clover|test_sandbox_contract, test_timeout_never_reposts, test_retry_succeeds. No merchant request. Verify receipt, taxes, modifiers and unpaid kitchen ticket.|
|R5 Twilio|SDK signature validation on POST and stream. Live origin, timing and fallback unverified.|
|R6 SpeechRecognition|Google Cloud engine wired and response mocked. Real clip benchmark pending.|
|R7 Google Translate|Basic v2 request fixture and token preservation checks. Real quality unmeasured.|
|R8 92% accuracy|No real score. tools.evaluate provides language and overall reports.|
|R9 500+ interactions|No eligible dataset supplied. Five synthetic examples excluded.|
|R10 FastAPI|Original and expanded local integration tests and Compose readiness passed.|
|R11 PostgreSQL|Migrated schema, rollback and seeded orders tested on PostgreSQL 16.15. Compose smoke on 17.|
|R12 100+ concurrent sessions|110 simultaneous persisted carts observed in each local Locust run, with mocked external providers.|
|R13 p95 below 300 ms|First close p95 1300 ms, repeat 87 ms. Repeat aggregate 59 ms, p99 350 ms. Local test endpoints only. Reproduction pending.|

## Verification performed

59 pytest cases passed. Coverage.py measured 90% statement coverage of backend/app (1,061 statements, 102 missed). Ruff lint and formatting, Alembic drift check, Compose build and health, scripted mock order and CloudFormation lint passed locally. GitHub Actions passed on the initial PR revision. Check the latest commit for the review fixes. No AWS stack was created. See [raw load evidence](LOAD.md) and [external checks](VERIFY.md).

## Operational limitations

- Speech segmentation uses energy thresholds and pauses during outbound playback. No barge-in, trained language classifier or evidence of accuracy in restaurant noise. Short language selection is in English or DTMF. The parser intentionally declines many free-form requests. Only predefined preparation choices reach Clover.
- Cart holds one selection per modifier group. Duplicate variants may require staff to disambiguate. Tax uses per-line basis points. The worker submits inventory IDs to sandbox. Verify the resulting Clover price against the readback. No automatic kitchen status feed, real merchant OAuth lifecycle or reconciliation by guessed remote ID.
- Approval means local recording followed by asynchronous submission. A caller does not hear a verified kitchen receipt. Uncertain creates require an operator. Submission attempts are bounded for connection failures. The cloud alert path still needs a delivery drill.
- Production requires a staffed fallback, verified retention and consent rules, ingress throttling, dependency review, secret rotation, backup restoration, availability testing and an authorized deployment. No SLA follows from a local minute of Locust.

## Résumé wording

Safe now: “Built a FastAPI/PostgreSQL pickup-ordering prototype with signed Twilio media handling, menu-based corrections and a retry-aware Clover sandbox adapter.”

After independent reproduction, qualify load numbers with the local transcript workload and mocked providers. After live validation, report the actual correct count, denominator, language breakdown and test conditions. Omit the 92%, 500+, live language and kitchen claims until supported. If measurements fall below the draft, replace the figures with measured values.
