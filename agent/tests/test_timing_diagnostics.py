import logging
import pytest
from agent.windows.diagnostics import timed
from agent.net.https import _route_label


def test_route_labels_never_include_ids_queries_or_unknown_paths():
    assert _route_label('/api/v1/agent/commands/private-id/ack?token=secret')=='agent.command_ack'
    assert _route_label('/api/v1/agent/events')=='agent.events'
    assert _route_label('/something/private?password=secret')=='other'


def test_fast_failure_is_traced_without_exception_message(caplog,monkeypatch):
    monkeypatch.delenv('OGK_TIMING_TRACE',raising=False)
    with caplog.at_level(logging.WARNING),pytest.raises(RuntimeError):
        with timed('test.stage',route='agent.events'):
            raise RuntimeError('private message must not be logged')
    assert 'error=RuntimeError' in caplog.text
    assert 'private message' not in caplog.text
