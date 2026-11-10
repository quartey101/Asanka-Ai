# Asanka-AI

A multilingual phone ordering system for Asanka Delight, a Ghanaian restaurant. Callers order in English, Twi, Ga, Ewe, French, or Spanish; the system reads the order back and creates it in the restaurant's Clover POS, with a human fallback at any point.

**Stack:** Python, FastAPI, PostgreSQL, Docker, Twilio, Khaya AI (GhanaNLP), Clover REST API, AWS.

## Local setup

1. Copy `.env.example` to `.env` and fill in the values.
2. Start Postgres: `docker compose up -d` (host port 5433).
3. Create the virtual environment and install dependencies:
   ```
   cd backend
   python3.11 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```
4. Run the API from `backend/`: `uvicorn app.main:app --reload`
5. Check `http://127.0.0.1:8000/health`.

## Status

Phase 1 (foundation) in progress.
