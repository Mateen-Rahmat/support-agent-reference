"""Wiring: build the provider, database, trace store and agent from settings."""

from __future__ import annotations

from aeh.providers import MockProvider, Provider, get_provider

from support_agent import db, mock_policy
from support_agent.agent import SYSTEM_PROMPT, SupportAgent
from support_agent.config import Settings
from support_agent.traces import TraceStore


def build_agent(
    settings: Settings | None = None,
    provider: Provider | None = None,
    db_path: str | None = None,
    trace: bool = True,
) -> SupportAgent:
    """Create a ready-to-use agent. Uses AEH_PROVIDER (default mock) when no provider is given."""
    settings = settings or Settings.from_env()
    provider = provider or get_provider()
    if isinstance(provider, MockProvider):
        mock_policy.install(provider, SYSTEM_PROMPT)
    conn = db.connect(db_path or settings.db_path)
    db.init_db(conn)
    traces = TraceStore(settings.trace_dir if trace else None)
    return SupportAgent(provider, conn, settings, traces)
