# Test strategy

Unit test parsing, audio, pricing and adapters with fixed fixtures. Integrate against migrated Postgres, signed HTTP and socket clients. Inject failures before and after remote writes. Exercise simultaneous callers, replay, disconnects and stale menus. Use a dedicated isolated database for load. Follow METRICS.md for holdout rules. Sandbox acceptance requires independent staff observation and reconciliation, including a negative test with a disconnected display.

## Reproduce

From backend, create a clean venv with Python 3.14, activate it and run the following with a local PostgreSQL role permitted to create a database. Use an empty disposable database. Tests truncate tables in asanka_test* databases.
```sh
pip install -r dev.txt
createdb asanka_test_local
export DATABASE_URL=postgresql:///asanka_test_local
alembic upgrade head
alembic check
ruff check .
ruff format --check .
python -m pytest -q --cov=app --cov-report=term-missing
python -m tools.evaluate examples/synthetic.jsonl --origin synthetic
```
Use `SPEECH_MODE=mock` for synthetic evaluations. GitHub Actions runs lint, schema drift checks and pytest against Postgres 17 on push and pull request. Local test coverage measures app only. The warnings observed concern Starlette TestClient's httpx transport and SpeechRecognition's compatibility aifc package. Check dependency updates separately.

Test map: test_database and test_orders exercise rollback and pricing. test_twilio drives signed requests and audio frames with fake recognition. test_speech covers provider boundaries. test_dialog, test_matching, test_conversation and test_eval cover state, isolation, synthetic labeling and whole-call scoring. test_clover uses mock transport, a lost response, retry and quarantine. test_metrics checks access and omission of identifiers. See LOAD.md and VERIFY.md for non-unit evidence.
