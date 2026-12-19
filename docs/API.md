# API and trust boundaries

|Method and path|Caller|Contract|
|---|---|---|
|GET /live|probe|process liveness|
|GET /health or /ready|probe|200 if SELECT 1 succeeds, otherwise 503. Check migrations and menu separately|
|POST /twilio/voice|Twilio|signed form with AccountSid and CallSid. Returns TwiML greeting and one-use stream URL|
|WSS /twilio/media/{nonce}|Twilio|signed upgrade, start, inbound μ-law media or DTMF, outbound media and mark acknowledgements, stop|
|POST /twilio/status|Twilio|signed form including CallStatus. Closes abandoned calls|
|POST /twilio/finish|Twilio|signed redirect after stream. Dial staff or hang up|
|GET /metrics|operator|Bearer METRICS_TOKEN, JSON|
|GET /dashboard|operator|same header, rendered HTML|

Reject unsigned forms with 403 and unauthorized dashboards with 401. Use the exact configured origin and no query string. Twilio form limit 16 KiB. Stream message limit 32 KiB, connection budget 10 minutes, silence prompts after roughly 8 seconds, 3 unclear turns before handoff. Wait for playback before speaking. Barge-in is unsupported. Do not log request bodies or full stream URLs.

Dashboard counts all calls in the selected DB, including demos. Calls begin with English as the default. Completion means local confirmation. Correction includes modification, removal and quantity changes. Latency includes selected language turns with recorded timing. The API offers no public write endpoint for an arbitrary order. Database maintenance, menu sync, POS reconciliation and the separate loopback load harness use [the runbook](RUNBOOK.md).
