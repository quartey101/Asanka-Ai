"""North America sandbox only. No payment or production host."""

from hashlib import sha256
from typing import Protocol

import httpx

from app.core.config import Settings
from app.models.order import Line
from app.schemas.order import Menu


class POS(Protocol):
    mode: str

    def create(self, key: str, lines: list[Line]) -> str: ...
    def lookup(self, key: str, receipt: str) -> dict: ...


class MockPOS:
    mode = "mock"

    def create(self, key: str, lines: list[Line]) -> str:
        return "mock-" + key

    def lookup(self, key: str, receipt: str) -> dict:
        return {"id": "mock-" + key, "state": "simulated"}


def cart(lines: list[Line], order_type: str) -> dict:
    if not lines or not order_type:
        raise ValueError("empty order or pickup type")
    return {
        "orderCart": {
            "orderType": {"id": order_type},
            "lineItems": [
                {
                    "item": {"id": line.item_id},
                    "modifications": [
                        {"modifier": {"id": o["id"]}} for o in line.options
                    ],
                }
                for line in lines
                for _ in range(line.quantity)
            ],
        }
    }


class Sandbox:
    mode = "sandbox"

    def __init__(self, s: Settings, transport: httpx.BaseTransport | None = None):
        if not (
            s.clover_mode == self.mode
            and s.clover_merchant_id
            and s.clover_api_key
            and s.clover_api_key.get_secret_value()
            and s.clover_order_type
        ):
            raise ValueError("sandbox settings required")
        self.order_type = s.clover_order_type
        self.client = httpx.Client(
            base_url=f"https://apisandbox.dev.clover.com/v3/merchants/{s.clover_merchant_id}/",
            headers={
                "Authorization": "Bearer " + s.clover_api_key.get_secret_value(),
                "User-Agent": "AsankaAI/1.0",
            },
            timeout=7,
            transport=transport,
        )

    def request(self, method: str, path: str, key: str, **kwargs) -> dict:
        # TODO(verify-docs) No assumed server-side deduplication for atomic orders.
        return (
            self.client.request(
                method, path, headers={"Idempotency-Key": key}, **kwargs
            )
            .raise_for_status()
            .json()
        )

    def create(self, key: str, lines: list[Line]) -> str:
        result = self.request(
            "POST", "atomic_order/orders", key, json=cart(lines, self.order_type)
        )
        if not isinstance(result.get("id"), str) or not result["id"]:
            raise ValueError("missing receipt")
        return result["id"]

    def lookup(self, key: str, receipt: str) -> dict:
        if not receipt.isalnum():
            raise ValueError("invalid receipt")
        return self.request("GET", "orders/" + receipt, key + "-lookup")

    def pages(self, path: str, expand: str) -> list[dict]:
        rows = []
        while True:
            key = sha256(f"{path}:{expand}:{len(rows)}".encode()).hexdigest()
            page = self.request(
                "GET",
                path,
                key,
                params={"limit": 100, "offset": len(rows), "expand": expand},
            )["elements"]
            rows.extend(page)
            if len(page) < 100:
                return rows
            if len(rows) >= 10000:
                raise ValueError("inventory too large, review pagination")

    def sync(self, curated: Menu) -> Menu:
        # Import only explicitly allowed pickup SKUs. Preserve reviewed aliases and tax rules.
        menu = curated.model_copy(deep=True)
        items = {x["id"]: x for x in self.pages("items", "modifierGroups")}
        groups = {x["id"]: x for x in self.pages("modifier_groups", "modifiers")}
        for d in menu.items:
            row = items.get(d.id, {})
            d.available = (
                d.available
                and row.get("available") is True
                and not any(
                    row.get(k) for k in ("hidden", "deleted", "isAgeRestricted")
                )
            )
            if not d.available:
                continue
            d.cents = row["price"]
            d.name = row["name"]
            mods = {
                o["id"]: o
                for g in row.get("modifierGroups", {}).get("elements", [])
                for o in groups[g["id"]]["modifiers"]["elements"]
            }
            for opt in d.options:
                remote = mods.get(opt.id, {})
                opt.available = opt.available and remote.get("available") is True
                if opt.available:
                    opt.name = remote["name"]
                    opt.cents = remote["price"]
            if set(d.required) - {o.category for o in d.options if o.available}:
                d.available = False
        return Menu.model_validate(menu.model_dump())


def adapter(settings: Settings) -> POS:
    return MockPOS() if settings.clover_mode == "mock" else Sandbox(settings)
