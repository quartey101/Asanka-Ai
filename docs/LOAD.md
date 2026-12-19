# Local performance evidence

Agent-run smoke benchmarks, pending independent reproduction. Apple M1 macOS, Python 3.14.7, one Uvicorn process, PostgreSQL 16.15 on the same host, psycopg2 pool 5+5, Locust 2.48.0. Each run used a fresh dedicated DB and the example menu. 110 users at 10/s, 60 seconds total, random think time 0.7–1.3 s (unseeded). Repeated additions, edits, review and removal. A user enters the active set only on successful persisted session creation and leaves before close. Single-process Locust. No actual audio, PSTN, POS, worker, provider wait or production networking. The HTTP harness invokes the same database turn service as media processing. It does not measure production webhook or socket latency.

|Run / endpoint|Requests|p50 ms|p95 ms|p99 ms|Failures|
|---|---:|---:|---:|---:|---:|
|a6db97b open|110|24|180|180|0|
|a6db97b turn|5842|7|93|400|0|
|a6db97b close|110|1200|1300|1300|0|
|a6db97b all|6062|8|180|1200|0|
|cfe990b open|110|22|69|88|0|
|cfe990b turn|5984|7|33|360|0|
|cfe990b close|110|77|87|90|0|
|cfe990b all|6204|7|59|350|0|

See evidence/*.csv for Locust's approximate histograms and *.json for exact turn samples summarized while at least 100 sessions were active. Both peaked at 110. Time at or above 100 was 51.09 and 50.75 seconds respectively. Second plateau p95 was 30.10 ms, p99 408.46 ms. The first run missed the per-endpoint target. Replaced read-then-write closure with a single conditional UPDATE and checked close responses. Other host activity including Docker startup varied. Two runs do not isolate causality or establish a production SLO. The second run passes the defined local p95 check. Tail spikes merit profiling.

From backend with the development venv activated:
```sh
pip install -r load/requirements.txt
createdb asanka_load_repeat
DATABASE_URL=postgresql:///asanka_load_repeat sh load/run.sh
```
Run only on a fresh scratch database. The script replaces the menu. Save the printed JSON, reports/calls_stats.csv, failure CSV, git rev-parse HEAD, machine details and simultaneous workloads. Report every run including failures. Repeat with a prolonged soak before sizing capacity.
