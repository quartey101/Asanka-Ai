from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped as M
from sqlalchemy.orm import mapped_column as col

from app.core.database import Base


def now() -> datetime:
    return datetime.now(UTC)


class Customer(Base):
    __tablename__ = "customers"
    id: M[int] = col(primary_key=True)
    name: M[str | None]
    phone: M[str | None]


class Item(Base):
    __tablename__ = "menu_items"
    id: M[str] = col(primary_key=True)
    name: M[str]
    cents: M[int]
    available: M[bool]
    aliases: M[list] = col(JSONB)
    required: M[list] = col(JSONB)
    tax_bps: M[int]
    __table_args__ = (CheckConstraint("cents>=0 AND tax_bps BETWEEN 0 AND 10000"),)


class Modifier(Base):
    __tablename__ = "modifiers"
    item_id: M[str] = col(ForeignKey("menu_items.id"), primary_key=True)
    id: M[str] = col(primary_key=True)
    name: M[str]
    category: M[str]
    cents: M[int]
    available: M[bool]


class Call(Base):
    __tablename__ = "calls"
    sid: M[str] = col(primary_key=True)
    customer_id: M[int | None] = col(ForeignKey("customers.id"))
    language: M[str] = col(default="en")
    state: M[str] = col(default="greeting")
    data: M[dict] = col(JSONB, default=dict)
    started: M[datetime] = col(DateTime(timezone=True), default=now, index=True)
    ended: M[datetime | None] = col(DateTime(timezone=True))
    stream: M[str | None]


class Event(Base):
    __tablename__ = "events"
    id: M[int] = col(primary_key=True)
    sid: M[str] = col(ForeignKey("calls.sid"))
    key: M[str]
    kind: M[str]
    ms: M[float | None]
    created: M[datetime] = col(DateTime(timezone=True), default=now)
    __table_args__ = (UniqueConstraint("sid", "key"),)


class Order(Base):
    __tablename__ = "orders"
    id: M[str] = col(primary_key=True, default=lambda: uuid4().hex)
    sid: M[str] = col(ForeignKey("calls.sid"), unique=True)
    confirmed: M[datetime] = col(DateTime(timezone=True), default=now)
    subtotal: M[int]
    tax: M[int]
    total: M[int]
    preparation: M[str] = col(default="pending")
    payment: M[str] = col(default="unpaid")
    status: M[str] = col(default="queued", index=True)
    destination: M[str] = col(server_default="mock")
    pos_id: M[str | None] = col(unique=True)
    attempts: M[int] = col(default=0)
    due: M[datetime] = col(DateTime(timezone=True), default=now)
    remote_state: M[str | None]
    __table_args__ = (
        CheckConstraint(
            "payment='unpaid' AND total=subtotal+tax AND tax>=0 AND subtotal>=0"
        ),
        CheckConstraint("status in ('queued','sending','review','accepted','failed')"),
    )


class Line(Base):
    __tablename__ = "order_items"
    id: M[int] = col(primary_key=True)
    order_id: M[str] = col(ForeignKey("orders.id"), index=True)
    item_id: M[str] = col(ForeignKey("menu_items.id"))
    name: M[str]
    quantity: M[int]
    unit: M[int]
    options: M[list] = col(JSONB)
    __table_args__ = (CheckConstraint("quantity BETWEEN 1 AND 20 AND unit>=0"),)
