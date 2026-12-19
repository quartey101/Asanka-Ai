# What Benjamin and the restaurant need to verify

Use an isolated test number, a test merchant and consenting speakers. Never put a key, audio, customer information or unredacted logs in a chat, commit or screenshot. Use environment variables or an ignored local .env. Commands below run from backend in the development venv unless stated otherwise. Run live adapters on the host with the same database as the worker, separate from demo/test/load databases. Keep the default modes until their prerequisites are met.

## 1. Pickup catalog

Copy menu.example.json to private/menu.json under backend. The exact contract is [menu.schema.json](menu.schema.json). Supply the pickup allowlist with real IDs from the **sandbox** merchant first. Each item has id, name, cents, tax_bps, optional available, aliases, required category names and options. Each option has id, name, category, cents and optional available. Use integer US cents and basis points (500 means 5%). Groups permit one selection each. Size and preparation instructions must be approved modifiers. Do not encode free-form instructions in names. Label local-language aliases with native reviewers. Verify that taxes round per line, prices are fixed and no stacked or inclusive taxes apply. Otherwise keep staff handoff and extend pricing before accepting orders.

```sh
python -c 'from app.schemas.order import Menu; from pathlib import Path; Menu.model_validate_json(Path("private/menu.json").read_text())'
```

## 2. Speech and language

Enable Cloud Speech-to-Text, Cloud Translation Basic and Text-to-Speech on a Google test project. Grant only required API use. Set GOOGLE_APPLICATION_CREDENTIALS to an absolute, readable credentials file outside Git. Install FLAC locally with `brew install flac`. Containers include FLAC. For ECS, GOOGLE_ADC_JSON is supplied through Secrets Manager. For Compose live speech, mount the file read-only at the path visible inside the API or use the host. Google documentation covers [translation](https://cloud.google.com/translate/docs/reference/rest/v2/translate), [TTS sample rate](https://cloud.google.com/text-to-speech/docs/reference/rest/v1/AudioConfig) and [SpeechRecognition's Cloud wrapper](https://github.com/Uberi/speech_recognition/blob/master/speech_recognition/recognizers/google_cloud.py).

Create a [Khaya account and key](https://docs.khaya.ai/getting-started) and set KHAYA_API_KEY. Review [ASR](https://docs.khaya.ai/asr/overview), [translation](https://docs.khaya.ai/translation/overview) and [voice synthesis](https://docs.khaya.ai/tts/overview). Use SPEECH_MODE=live only with permission and billing limits. Test spoken and synthesized names, negation, mixed speech, quantities, marker preservation and call quality in every locale. Verify 8 kHz source acceptance, mono WAV output and default speakers. Khaya confidence is unknown. A missing ASR score is not a calibrated success. Translation has no calibrated confidence here. Missing placeholders or empty output fail closed. Check Twi, Ga and Ewe especially with native speakers.

## 3. Clover sandbox only

Create a North American developer sandbox merchant. Grant Read Inventory, Read Orders and Write Orders. Generate a [merchant test token](https://docs.clover.com/dev/docs/using-api-tokens) or provide a current authorized bearer token in CLOVER_API_KEY. Set CLOVER_MERCHANT_ID, CLOVER_ORDER_TYPE to its pickup type ID and CLOVER_MODE=sandbox on both API and worker. Keep the app off production. Token installation, expiry and rotation are operator-managed. Before any live version implement merchant consent and secure [OAuth refresh](https://docs.clover.com/dev/docs/refresh-access-tokens). Production hosts are intentionally absent.
```sh
alembic upgrade head
python -m app.worker sync --menu private/menu.json
python -m app.worker run
```
Sync replaces the local menu. Use a dedicated DB. Review [items](https://docs.clover.com/dev/reference/inventorygetitems), [modifier groups](https://docs.clover.com/dev/reference/modifiergetmodifiergroups), [atomic orders](https://docs.clover.com/dev/docs/create-an-atomic-order) and [lookup](https://docs.clover.com/dev/reference/ordergetorder). TODO(verify-docs) Check available and hidden flags, expansion completeness, modifier price and availability, tax rounding, one line per unit, required fields and receipt shape against the actual merchant. Unknown availability disables a choice. Verify the Idempotency-Key header contract for each endpoint. The worker relies on local uniqueness and quarantine, never on an assumed Clover guarantee. No test order was sent during this build.

## 4. Twilio

Start `uvicorn app.main:app --no-access-log` in another shell. Expose through a trusted HTTPS endpoint supporting WSS. Set PUBLIC_URL to the exact external https origin without a path, TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN and STAFF_NUMBER (staffed E.164 test destination, different from the inbound number). Restart with these settings. In the Twilio console choose a voice-capable **test** number. Configure incoming voice POST to /twilio/voice and call status POST to /twilio/status on that origin. Set a separate employee fallback for outages. See [signature validation](https://www.twilio.com/docs/usage/webhooks/webhooks-security), [Connect and Stream](https://www.twilio.com/docs/voice/twiml/stream) and [stream messages](https://www.twilio.com/docs/voice/media-streams/websocket-messages).

TODO(verify-docs) Verify the signed HTTPS upgrade URL through the actual proxy, stream completion redirect, status callbacks, supported DTMF timing and caller ID for staff forwarding. Never disable verification to troubleshoot. Dial only after setting up test identities. Wait until greeting ends, then press 1 English, 2 Twi, 3 Ga, 4 Ewe, 5 French, 6 Spanish or 0 for staff. Confirm one order, hang up before confirming another, simulate silence, staff, allergens, duplicate events and corrections. Check orders stay separate.

## 5. Kitchen acceptance

With authorized staff, compare every line, modifier, total, unpaid status, merchant ID and creation time in the sandbox. Check the actual pickup ticket routing on the merchant's test device. Record confirmation and first kitchen visibility on synchronized clocks. Verify a duplicate callback produces one ticket. Confirm no canceled or abandoned cart appears. Verify cashier association manually. [Clover's order FAQ](https://docs.clover.com/dev/docs/orders-faqs) distinguishes Orders/Register and Dining. The [print API](https://docs.clover.com/dev/docs/printing-orders-rest-api) is separate. A successful create cannot certify routing or preparation. If sandbox hardware cannot show it, keep the gate open. Never fire a production ticket without explicit approval.

## 6. Real evidence

Use [TESTSET.md](TESTSET.md) and [METRICS.md](METRICS.md). Set SPEECH_MODE=live. Keep unedited ASR hypotheses in a separate labeled file from human transcripts. Handle ASR errors as missed turns. Capture hypotheses during a controlled, consented labeling session. The WER tool emits only aggregate measures and timings.
```sh
mkdir -p reports
python -m tools.benchmark private/audio > reports/wer.json
python -m tools.evaluate private/human.jsonl --origin real --menu private/menu.json > reports/human.json
python -m tools.evaluate private/asr.jsonl --origin real --menu private/menu.json > reports/voice.json
python -m tools.evaluate private/asr.jsonl --origin real --menu private/menu.json --exact > reports/exact.json
python -m tools.outcomes private/outcomes.jsonl > reports/orders.json
```
Return redacted aggregate JSON, git revision, language counts, conditions, independent [load results](LOAD.md), and staff pass/fail observations. Retain real clips and labels privately. Change any résumé number that exceeds measured results. The AWS deployment prerequisites and variables are in [RUNBOOK.md](RUNBOOK.md).
