import pytest
from aeh.providers import MockProvider

from support_agent.app import build_agent
from support_agent.config import Settings


@pytest.fixture
def settings(tmp_path):
    return Settings(
        db_path=tmp_path / "db.sqlite", trace_dir=tmp_path / "traces", max_refund_usd=150
    )


@pytest.fixture
def agent(settings):
    return build_agent(settings=settings, provider=MockProvider(), db_path=":memory:")
