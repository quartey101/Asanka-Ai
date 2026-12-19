# Baseline 77eb15b

Inspected all tracked files on main. Two existing tests passed with Python 3.14.7 and a dedicated Homebrew PostgreSQL 16.15 database. The failure test overrides the session. No phone or order tests exist.

Keep the backend package, cached Pydantic settings, explicit psycopg2 URL normalization, lazy bounded pool, request-scoped sessions, /health contract and loopback DB mapping. FastAPI dispatches the synchronous route in a thread. SQLAlchemy executes SELECT 1. Compose defines only Postgres. Requirements use lower bounds. The Dockerfile, domain models, schemas, POS, voice and speech files are empty. No migration, orchestration, CI, signature checks or accuracy evidence. Database URLs can leak through settings repr, debug tracebacks and raw access logs need attention. Production hides Swagger but still exposes the schema.

A separate older checkout at 67b8f92 has local edits. Its microphone experiment calls a different Google recognizer and catches wait timeout after listen. Its sample prices are unverified. Neither is a runnable regression suite. Left untouched. Historical README feature descriptions are goals.
