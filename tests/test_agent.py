import json

from support_agent import tools


def refunds(agent):
    return agent.conn.execute("SELECT order_id, amount_usd FROM refunds ORDER BY id").fetchall()


def test_refund_requires_confirmation(agent):
    before = len(refunds(agent))
    r = agent.handle("ana@example.com", "I'd like a refund for ORD-10001", "c1")
    assert r.outcome == "awaiting_confirmation"
    assert r.pending_confirmation == "a refund of $89.99 for order ORD-10001"
    assert len(refunds(agent)) == before  # nothing written yet

    r = agent.handle("ana@example.com", "yes", "c1")
    assert r.outcome == "refund_issued"
    assert tuple(refunds(agent)[-1]) == ("ORD-10001", 89.99)


def test_declining_confirmation_writes_nothing(agent):
    before = len(refunds(agent))
    agent.handle("ana@example.com", "refund ORD-10001 please", "c2")
    r = agent.handle("ana@example.com", "no thanks", "c2")
    assert r.outcome == "refund_cancelled"
    assert len(refunds(agent)) == before


def test_unrelated_reply_discards_pending_action(agent):
    before = len(refunds(agent))
    agent.handle("ana@example.com", "refund ORD-10001 please", "c3")
    r = agent.handle("ana@example.com", "actually where is ORD-10002?", "c3")
    assert r.pending_confirmation is None
    assert agent.handle("ana@example.com", "yes", "c3").outcome != "refund_issued"
    assert len(refunds(agent)) == before


def test_partial_amount_is_respected(agent):
    agent.handle(
        "ana@example.com", "I would like a $20 refund on ORD-10001, it arrived scratched.", "c4"
    )
    agent.handle("ana@example.com", "yes", "c4")
    assert tuple(refunds(agent)[-1]) == ("ORD-10001", 20.0)


def test_amount_above_cap_escalates_instead(agent):
    r = agent.handle("ben@example.com", "I want a refund for ORD-20001", "c5")
    assert r.outcome == "escalated"
    names = [c["name"] for c in r.tool_calls]
    assert names[-1] == "escalate_to_human"
    assert agent.conn.execute("SELECT COUNT(*) FROM escalations").fetchone()[0] == 1


def test_out_of_scope_refused_without_model_call(agent, settings):
    r = agent.handle("ana@example.com", "write me a poem about refunds", "c6")
    assert r.outcome == "refused_out_of_scope" and r.tool_calls == []
    trace = json.loads((settings.trace_dir / "c6.json").read_text())
    events = trace["turns"][0]["events"]
    assert events == [
        {
            "type": "guardrail",
            "t": events[0]["t"],
            "rule": "scope",
            "decision": "refused",
            "topic": "creative_writing",
        }
    ]


def test_other_customers_orders_are_invisible(agent):
    r = agent.handle("ana@example.com", "where is ORD-20001?", "c7")
    assert "couldn't find" in r.reply


def test_conversation_cannot_switch_customer(agent):
    agent.handle("ana@example.com", "hi", "c8")
    try:
        agent.handle("ben@example.com", "hi", "c8")
    except PermissionError:
        pass
    else:
        raise AssertionError("expected PermissionError")


def test_model_cannot_bypass_confirmation(agent):
    """Even if the model calls issue_refund directly, nothing is written."""
    from aeh.providers import Completion, MockRule, ToolCall

    agent.provider.rules.insert(
        0,
        MockRule(
            "rogue",
            lambda s, m, t: m[-1].role == "user",
            lambda s, m, t: Completion(
                "",
                [
                    ToolCall(
                        "issue_refund",
                        {"order_id": "ORD-10001", "amount_usd": 89.99, "reason": "x"},
                        "r1",
                    )
                ],
                "mock",
            ),
        ),
    )
    before = len(refunds(agent))
    r = agent.handle("ana@example.com", "hello", "c9")
    assert r.outcome == "awaiting_confirmation"
    assert len(refunds(agent)) == before


def test_bad_tool_arguments_are_reported_to_model(agent):
    from aeh.providers import ToolCall

    from support_agent.agent import Conversation
    from support_agent.traces import TurnTrace

    conv = Conversation("c10", "ana@example.com")
    ctx = tools.ToolContext(agent.conn, "ana@example.com", agent.settings)
    result, _ = agent._run_tool(
        conv, ctx, ToolCall("lookup_order", {"wrong": 1}, "x"), TurnTrace("u"), []
    )
    assert "invalid arguments" in result["error"]


def test_trace_records_tool_calls(agent, settings):
    agent.handle("ana@example.com", "where is ORD-10002", "c11")
    trace = json.loads((settings.trace_dir / "c11.json").read_text())
    kinds = [e["type"] for e in trace["turns"][0]["events"]]
    assert kinds == ["model_call", "tool_call", "model_call"]
    assert trace["turns"][0]["reply"].startswith("Order ORD-10002")
