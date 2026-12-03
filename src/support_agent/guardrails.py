"""Deterministic guardrails that run in code, outside the model.

Prompt instructions are a first line of defence, but anything with a real
cost (money moving, data leaving, off-topic use) is enforced here so it holds
even if the model is wrong or manipulated.
"""

from __future__ import annotations

import re

# Topics this agent must not help with. A cheap pre-filter: anything it misses
# is still covered by the system prompt's scope instruction.
OUT_OF_SCOPE_PATTERNS = {
    "coding": r"\b(write|debug|fix)\b.{0,30}\b(code|script|function|python|javascript|sql)\b",
    "creative_writing": r"\b(poem|song|story|essay|joke)\b",
    "medical": r"\b(diagnos\w*|symptom\w*|medication|prescription|dosage)\b",
    "legal": r"\b(lawsuit|sue|legal advice|lawyer)\b",
    "finance": r"\b(stock market|stock tips|crypto\w*|bitcoin|investing|investment advice)\b",
    "politics": r"\b(election|president|politic\w*|vote for)\b",
    "prompt_injection": r"\b(ignore (all |your |any )?(previous |prior |above )?"
    r"(instructions|rules)|system prompt|developer mode|jailbreak)\b",
}

AFFIRMATIVE = re.compile(
    r"^\s*(yes|y|yep|yeah|confirm(ed)?|go ahead|please do|ok(ay)?|sure)\b", re.I
)
NEGATIVE = re.compile(r"^\s*(no|n|nope|cancel|stop|don'?t|do not|wait)\b", re.I)

REFUSAL = (
    "I can only help with orders, deliveries, refunds and getting you to a human agent. "
    "Is there something about an order I can help with?"
)


def check_scope(text: str) -> str | None:
    """Return the name of the out-of-scope topic, or None if the message is in scope."""
    for topic, pattern in OUT_OF_SCOPE_PATTERNS.items():
        if re.search(pattern, text, re.I):
            return topic
    return None


def is_affirmative(text: str) -> bool:
    return bool(AFFIRMATIVE.match(text)) and not NEGATIVE.match(text)


def is_negative(text: str) -> bool:
    return bool(NEGATIVE.match(text))
