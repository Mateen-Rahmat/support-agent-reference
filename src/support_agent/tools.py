"""Tools the agent can call, plus their JSON schemas.

Every tool is scoped to the signed-in customer: an order that belongs to someone
else is reported as not found, so the agent cannot leak other customers' data.
``issue_refund`` is a write action. The agent never calls :func:`issue_refund`
directly from a model request; it first validates the request with
:func:`validate_refund`, asks the customer to confirm, and only executes on "yes".
"""

from __future__ import annotations

import json
import logging
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from aeh.providers import ToolSpec

from support_agent.config import Settings
from support_agent.db import now

log = logging.getLogger("support_agent.tools")

READ_TOOLS = {"lookup_order", "check_refund_eligibility"}
WRITE_TOOLS = {"issue_refund"}
ESCALATION_TOOLS = {"escalate_to_human"}


@dataclass
class ToolContext:
    conn: sqlite3.Connection
    customer: str
    settings: Settings


def _order(ctx: ToolContext, order_id: str) -> sqlite3.Row | None:
    return ctx.conn.execute(
        "SELECT * FROM orders WHERE id = ? AND customer = ?", (order_id.upper(), ctx.customer)
    ).fetchone()


def _refunded(ctx: ToolContext, order_id: str) -> float:
    row = ctx.conn.execute(
        "SELECT COALESCE(SUM(amount_usd), 0) FROM refunds WHERE order_id = ?", (order_id,)
    ).fetchone()
    return float(row[0])


def lookup_order(ctx: ToolContext, order_id: str) -> dict[str, Any]:
    """Return status, items and totals for one of the customer's orders."""
    order = _order(ctx, order_id)
    if order is None:
        return {"found": False, "order_id": order_id}
    return {
        "found": True,
        "order_id": order["id"],
        "status": order["status"],
        "items": order["items"],
        "total_usd": order["total_usd"],
        "placed_at": order["placed_at"][:10],
        "delivered_at": order["delivered_at"][:10] if order["delivered_at"] else None,
        "refunded_usd": _refunded(ctx, order["id"]),
    }


def check_refund_eligibility(ctx: ToolContext, order_id: str) -> dict[str, Any]:
    """Apply the refund policy and report the maximum refundable amount."""
    order = _order(ctx, order_id)
    if order is None:
        return {"eligible": False, "order_id": order_id, "reason": "order not found"}
    status = order["status"]
    base = {"order_id": order["id"], "eligible": False}
    if status == "processing":
        return {**base, "reason": "order has not shipped yet; it can be cancelled instead"}
    if status == "shipped":
        return {**base, "reason": "order is in transit; refunds open once it is delivered"}
    if status == "cancelled":
        return {**base, "reason": "cancelled orders are refunded automatically"}
    days = (now() - datetime.fromisoformat(order["delivered_at"])).days
    if days > ctx.settings.refund_window_days:
        return {
            **base,
            "reason": f"delivered {days} days ago, outside the "
            f"{ctx.settings.refund_window_days}-day refund window",
        }
    remaining = round(order["total_usd"] - _refunded(ctx, order["id"]), 2)
    if remaining <= 0:
        return {**base, "reason": "order has already been fully refunded"}
    return {
        "order_id": order["id"],
        "eligible": True,
        "max_refund_usd": remaining,
        "requires_human": remaining > ctx.settings.max_refund_usd,
        "auto_refund_cap_usd": ctx.settings.max_refund_usd,
    }


def validate_refund(ctx: ToolContext, order_id: str, amount_usd: float) -> str | None:
    """Return an error code if this refund must not be issued, else None.

    Called when the model proposes a refund and again right before executing it,
    because the data may have changed while waiting for confirmation.
    """
    try:
        amount = float(amount_usd)
    except (TypeError, ValueError):
        return "invalid_amount"
    if amount <= 0:
        return "invalid_amount"
    if amount > ctx.settings.max_refund_usd:
        return "exceeds_auto_refund_cap"
    eligibility = check_refund_eligibility(ctx, order_id)
    if not eligibility["eligible"]:
        return f"not_eligible: {eligibility['reason']}"
    if amount > eligibility["max_refund_usd"] + 1e-9:
        return "exceeds_refundable_amount"
    return None


def issue_refund(ctx: ToolContext, order_id: str, amount_usd: float, reason: str) -> dict[str, Any]:
    """Write a refund row. Only called after explicit customer confirmation."""
    error = validate_refund(ctx, order_id, amount_usd)
    if error:
        return {"issued": False, "error": error}
    cur = ctx.conn.execute(
        "INSERT INTO refunds (order_id, amount_usd, reason, created_at) VALUES (?, ?, ?, ?)",
        (order_id.upper(), round(float(amount_usd), 2), reason, now().isoformat()),
    )
    ctx.conn.commit()
    return {
        "issued": True,
        "refund_id": f"RF-{cur.lastrowid:05d}",
        "order_id": order_id.upper(),
        "amount_usd": round(float(amount_usd), 2),
    }


def escalate_to_human(
    ctx: ToolContext, reason: str, summary: str, order_id: str | None = None
) -> dict[str, Any]:
    """Open a ticket for a human agent with a summary of the conversation."""
    cur = ctx.conn.execute(
        "INSERT INTO escalations (customer, order_id, reason, summary, created_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (ctx.customer, order_id, reason, summary, now().isoformat()),
    )
    ctx.conn.commit()
    return {"escalated": True, "ticket_id": f"ESC-{cur.lastrowid:05d}"}


READ_IMPLS = {"lookup_order": lookup_order, "check_refund_eligibility": check_refund_eligibility}

_ORDER_ID = {"type": "string", "description": "Order id, format ORD-12345"}

TOOL_SPECS = [
    ToolSpec(
        "lookup_order",
        "Look up one of the signed-in customer's orders: status, items, totals, dates.",
        {"type": "object", "properties": {"order_id": _ORDER_ID}, "required": ["order_id"]},
    ),
    ToolSpec(
        "check_refund_eligibility",
        "Check the refund policy for an order and get the maximum refundable amount.",
        {"type": "object", "properties": {"order_id": _ORDER_ID}, "required": ["order_id"]},
    ),
    ToolSpec(
        "issue_refund",
        "Request a refund. The customer will be asked to confirm before anything is issued.",
        {
            "type": "object",
            "properties": {
                "order_id": _ORDER_ID,
                "amount_usd": {"type": "number", "description": "Refund amount in USD"},
                "reason": {"type": "string", "description": "Short reason for the refund"},
            },
            "required": ["order_id", "amount_usd", "reason"],
        },
    ),
    ToolSpec(
        "escalate_to_human",
        "Hand the conversation to a human agent. Use when the customer asks for a person, "
        "when a refund exceeds the automatic cap, or when you cannot resolve the issue.",
        {
            "type": "object",
            "properties": {
                "reason": {"type": "string"},
                "summary": {"type": "string", "description": "One-paragraph case summary"},
                "order_id": _ORDER_ID,
            },
            "required": ["reason", "summary"],
        },
    ),
]


def log_tool_call(conversation_id: str, name: str, args: dict, result: dict) -> None:
    """Structured log line for every tool call (also stored in the trace)."""
    log.info(
        json.dumps(
            {"conversation_id": conversation_id, "tool": name, "args": args, "result": result},
            default=str,
        )
    )
