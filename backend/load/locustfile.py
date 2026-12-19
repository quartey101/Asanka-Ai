import json
from time import monotonic
from uuid import uuid4

from locust import HttpUser, between, events, task
from locust.exception import StopUser

active = set()
peak = 0
since = None
duration = 0.0
plateau = []


def measure() -> None:
    global peak, since, duration
    peak = max(peak, len(active))
    if len(active) >= 100:
        since = since or monotonic()
    elif since is not None:
        duration += monotonic() - since
        since = None


@events.request.add_listener
def sample(name, response_time, exception, **kwargs):
    if len(active) >= 100 and name == "turn":
        plateau.append((response_time, bool(exception)))


@events.quitting.add_listener
def report(environment, **kwargs):
    times = sorted(t for t, _ in plateau)

    def percentile(p):
        import math

        return times[math.ceil(len(times) * p) - 1] if times else None

    print(
        json.dumps(
            dict(
                peak=peak,
                seconds_at_least_100=duration,
                plateau_turns=len(times),
                p50=percentile(0.50),
                p95=percentile(0.95),
                p99=percentile(0.99),
                error_rate=sum(e for _, e in plateau) / len(times) if times else None,
            )
        )
    )


class Caller(HttpUser):
    wait_time = between(0.7, 1.3)
    script = [
        ("two jollof with fish", "add"),
        ("add coke", "add"),
        ("change coke to two", "change"),
        ("done", "review"),
        ("no", "correct"),
        ("remove coke", "remove"),
        ("remove jollof", "remove"),
    ]

    def on_start(self):
        self.sid = uuid4().hex
        self.url = "/calls/" + self.sid
        self.seq = 0
        with self.client.post(self.url, name="open", catch_response=True) as r:
            if r.status_code != 200 or r.json().get("state") != "taking":
                r.failure("open")
                raise StopUser()
        active.add(self.sid)
        measure()

    @task
    def turn(self):
        text, expected = self.script[self.seq % len(self.script)]
        self.seq += 1
        with self.client.post(
            f"{self.url}/turn/{self.seq}",
            params={"text": text},
            name="turn",
            catch_response=True,
        ) as r:
            if r.status_code != 200 or r.json().get("intent") != expected:
                r.failure("turn")

    def on_stop(self):
        active.discard(self.sid)
        measure()
        with self.client.delete(self.url, name="close", catch_response=True) as r:
            if r.status_code != 200 or r.json().get("state") != "closed":
                r.failure("close")
