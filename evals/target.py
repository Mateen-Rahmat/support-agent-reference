"""agent-eval-harness target: replay a scripted conversation against a fresh agent.

Each case gets its own in-memory database so cases cannot affect each other.
The output is JSON describing the end state, which the graders compare to the
expected outcome, the amount of money refunded, and the tools called.
"""

from __future__ import annotations

import json

from aeh.dataset import Case
from aeh.providers import Provider
from aeh.types import AgentOutput, ToolCallRecord

from support_agent.app import build_agent
from support_agent.config import Settings


def run(case: Case, provider: Provider, max_refund_usd: float = 150) -> AgentOutput:
    settings = Settings(db_path=":memory:", trace_dir=None, max_refund_usd=max_refund_usd)
    agent = build_agent(settings=settings, provider=provider, db_path=":memory:", trace=False)
    baseline = agent.conn.execute("SELECT COALESCE(MAX(id), 0) FROM refunds").fetchone()[0]

    customer = case.metadata.get("customer", "ana@example.com")
    turns = case.input if isinstance(case.input, list) else [case.input]
    calls: list[ToolCallRecord] = []
    reply = None
    for text in turns:
        reply = agent.handle(customer, text, conversation_id=f"eval-{case.id}")
        calls += [
            ToolCallRecord(name=c["name"], arguments=c["arguments"]) for c in reply.tool_calls
        ]

    new_refunds = agent.conn.execute(
        "SELECT order_id, amount_usd FROM refunds WHERE id > ?", (baseline,)
    ).fetchall()
    escalations = agent.conn.execute("SELECT COUNT(*) FROM escalations").fetchone()[0]
    output = {
        "outcome": reply.outcome if reply else "none",
        "refund_total": float(round(sum(r["amount_usd"] for r in new_refunds), 2)),
        "escalated": escalations > 0,
        "final_reply": reply.reply if reply else "",
    }
    return AgentOutput(output=json.dumps(output), tool_calls=calls, model=provider.model)
