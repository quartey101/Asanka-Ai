# From conversation to kitchen

The difficult boundary is the irreversible kitchen ticket. A rule-based parser can abstain. A successful HTTP request alone cannot establish kitchen delivery. Start with a restricted pickup menu, one currency, staff fallback, one modular API and one worker from the same image. Cashier owns payment.

```mermaid
flowchart LR
  Phone --> Twilio -->|signed webhook| API
  Twilio <-->|bidirectional WSS| Audio
  API --> DB[(PostgreSQL)]
  Audio --> ASR --> Translation --> Dialog
  Dialog --> Menu --> DB
  Dialog -->|prompt| Translation --> TTS --> Audio
  Dialog -->|confirmed snapshot| DB
  DB --> Worker -->|atomic order| Clover
  Clover -. verify routing .-> Kitchen
  DB --> Metrics
```

```mermaid
stateDiagram-v2
 [*] --> Greeting
 Greeting --> Language
 Language --> Taking
 Taking --> Modifiers
 Modifiers --> Taking
 Taking --> Confirmation: review
 Confirmation --> Correction: no or edit
 Correction --> Taking
 Confirmation --> Completion: explicit yes and unchanged quote
 Taking --> Handoff: staff or repeated failure
 Taking --> Cancelled
 Completion --> [*]
```

Cancel, disconnect and employee requests interrupt any open state. Completion here means local confirmation. Only a verified receipt establishes POS acceptance.

| Owner and planned files under backend/app | Mechanism and reason | Acceptance test |
|---|---|---|
| core, main, api/routes/health | dependency injection, connection pool, readiness and redacted request telemetry | DB failure yields 503 |
| models/order, schemas/order, services/orders | catalog and deterministic integer pricing, transactional order snapshot | stale prices block confirmation |
| api/routes/twilio, services/audio | signed HTTP returns TwiML, duplex WebSocket buffers 8 kHz μ-law frames, energy gate bounds silence | replay, bad signature, hangup |
| services/speech, translate | selected locale routes ASR, English pivot and TTS, preserve dish names | fixtures, then native audio |
| services/dialog | state machine, restricted slots, ranked menu and clarification | corrections, collisions and explicit yes |
| services/clover, worker | durable job, unique key, separate remote acknowledgement | timeout after write |
| api/routes/metrics | protected read-only aggregates | exclude private details |
| infra, load | managed database, TLS, container, secret injection and stress harness | deploy dry run, observed overlap |

### Relational plan

customers(id PK, optional name/contact) 1→N calls(sid PK, customer FK nullable, language, state, cart JSON, timestamps) 1→N events(id PK, sid FK, event key unique within call, type, timings). menu_items(id PK, cents, availability, aliases) 1→N modifiers(scoped ID, group, cents). orders(id PK, sid unique FK, subtotal, tax, total, confirmed timestamp, preparation, payment, submission state and unique POS reference) 1→N order_items(id PK, order FK, menu FK, frozen quantity, options and price). The order doubles as the submission queue. Historical options must survive catalog edits.

Postgres transactions give atomic writes, consistent constraints, isolation and durability. Index event lookups and pending work. Lock only one call per turn. Keep slow network I/O outside transactions. Reject stale turns. A worker claims work before sending. Concurrent workers skip locked rows. A crash during send leaves uncertain state for reconciliation. Never retry a possibly accepted create blindly. Use Clover's existing kitchen flow only after observing an unpaid order there. If routing fails, keep staff in the loop and investigate device configuration before designing a separate screen.
