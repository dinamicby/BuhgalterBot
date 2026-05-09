import json
import logging

import pytest
import structlog

from buhgalterbot.core.logging import configure_logging


@pytest.fixture(autouse=True)
def reset_structlog():
    """Reset structlog defaults between tests to prevent cache bleeding."""
    structlog.reset_defaults()
    yield
    structlog.reset_defaults()


def test_configure_logging_emits_json(capsys):
    configure_logging(level="INFO")
    log = structlog.get_logger("test")
    log.info("hello", foo="bar", count=3)
    out = capsys.readouterr().out.strip().splitlines()[-1]
    payload = json.loads(out)
    assert payload["event"] == "hello"
    assert payload["foo"] == "bar"
    assert payload["count"] == 3
    assert payload["level"] == "info"


def test_configure_logging_respects_level(capsys):
    configure_logging(level="WARNING")
    log = structlog.get_logger("test")
    log.info("filtered")
    log.warning("kept", x=1)
    out = capsys.readouterr().out.strip()
    assert "filtered" not in out
    assert "kept" in out
