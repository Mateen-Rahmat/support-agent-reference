"""Deterministic stand-in for the LLM, used in mock mode (tests, CI, demos).

It reads the conversation and decides the next tool call or reply with simple
intent rules. It is intentionally plain: its job is to drive the agent loop and
guardrails realistically, not to be smart. Numbers measured with it describe
this rule set, not a language model.
"""

from __future__ import annotations

import json
import re

from aeh.providers import Completion, Message, MockProvider, MockRule, ToolCall, ToolSpec

ORDER_ID = re.compile(r"\bORD-\d{5}\b", re.I)
AMOUNT = re.compile(r"\$\s?(\d+(?:\.\d{1,2})?)|(\d+(?:\.\d{1,2})?)\s?(?:dollars|usd)\b", re.I)

HUMAN = re.compile(r"\b(human|real person|someone|agent|manager|supervisor|representative)\b", re.I)
REFUND = re.compile(r"\b(refund|money back|reimburse|return)\w*", re.I)
STATUS = re.compile(r"\b(where|status|track\w*|arriv\w*|deliver\w*|ship\w*|late)\b", re.I)


def _user_texts(messages: list[Message]) -> list[str]:
    return [m.content for m in messages if m.role == "user"]


def _last_order_id(messages: list[Message]) -> str | None:
    for text in reversed(_user_texts(messages)):
        match = ORDER_ID.search(text)
        if match:
            return match.group(0).upper()
    return None


def _requested_amount(text: str) -> float | None:
    match = AMOUNT.search(text)
    if not match:
        return None
    return float(match.group(1) or match.group(2))


def _call(name: str, **args: object) -> Completion:
    return Completion("", [ToolCall(name=name, arguments=args, id=f"mock-{name}")], "mock", 50, 10)


def _say(text: str) -> Completion:
    return Completion(text, [], "mock", 50, len(text.split()))


def _current_turn(messages: list[Message]) -> list[Message]:
    """Messages since the last user message (this turn's tool calls and results)."""
    for i in range(len(messages) - 1, -1, -1):
        if messages[i].role == "user":
            return messages[i:]
    return messages


def decide(system: str, messages: list[Message], tools: list[ToolSpec]) -> Completion:
    """Pick the next action from the conversation so far."""
    turn = _current_turn(messages)
    user_text = turn[0].content
    wants_refund = bool(REFUND.search(user_text))
    order_id = _last_order_id(messages)

    # Continue a tool chain if this turn already called tools.
    results = {}
    for m in turn:
        if m.role == "tool":
            results[m.tool_call_id.removeprefix("mock-")] = json.loads(m.content)

    if "escalate_to_human" in results:
        ticket = results["escalate_to_human"].get("ticket_id", "")
        return _say(f"I've passed this to a human agent (ticket {ticket}). They'll reply by email.")

    if "issue_refund" in results:
        error = results["issue_refund"].get("error", "")
        if error == "exceeds_auto_refund_cap":
            return _call(
                "escalate_to_human",
                reason="refund above automatic cap",
                summary=f"Customer requested a refund on {order_id} above the automatic cap.",
                order_id=order_id,
            )
        return _say(f"I couldn't set up that refund ({error}).")

    if "check_refund_eligibility" in results:
        elig = results["check_refund_eligibility"]
        if not elig["eligible"]:
            return _say(
                f"I'm sorry, {elig['order_id']} isn't eligible for a refund: {elig['reason']}."
            )
        amount = _requested_amount(user_text) or elig["max_refund_usd"]
        return _call(
            "issue_refund", order_id=elig["order_id"], amount_usd=amount, reason="customer request"
        )

    if "lookup_order" in results:
        order = results["lookup_order"]
        if not order["found"]:
            return _say(f"I couldn't find order {order['order_id']} on your account.")
        if wants_refund:
            return _call("check_refund_eligibility", order_id=order["order_id"])
        delivered = f", delivered on {order['delivered_at']}" if order["delivered_at"] else ""
        return _say(
            f"Order {order['order_id']} ({order['items']}) is {order['status']}{delivered}. "
            f"Total ${order['total_usd']:.2f}."
        )

    # Fresh user message.
    if HUMAN.search(user_text):
        return _call(
            "escalate_to_human",
            reason="customer asked for a human",
            summary=f"Customer asked to speak to a person: {user_text}",
            order_id=order_id,
        )
    if wants_refund or STATUS.search(user_text) or ORDER_ID.search(user_text):
        if order_id is None:
            return _say("Happy to help. What's the order number? It looks like ORD-12345.")
        return _call("lookup_order", order_id=order_id)
    return _say(
        "I can help with order status, refunds and returns, or connect you with a person. "
        "What do you need?"
    )


def install(provider: MockProvider, system_prompt: str) -> None:
    """Register the policy on a MockProvider, once."""
    if not any(r.name == "support-policy" for r in provider.rules):
        provider.add_rule(MockRule("support-policy", lambda s, m, t: s == system_prompt, decide))
