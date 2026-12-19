"""ECS bootstrap for an optionally injected Google credential document."""

import json
import os
import tempfile


def main() -> None:
    data = os.environ.pop("GOOGLE_ADC_JSON", "")
    if data and data != "{}":
        if not isinstance(json.loads(data), dict):
            raise ValueError("expected credential object")
        with tempfile.NamedTemporaryFile(mode="w", delete=False) as f:
            f.write(data)
            os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = f.name
    os.execvp(
        "uvicorn",
        [
            "uvicorn",
            "app.main:app",
            "--host",
            "0.0.0.0",
            "--no-access-log",
            "--ws-max-size",
            "32768",
            "--limit-concurrency",
            "250",
        ],
    )


if __name__ == "__main__":
    main()
