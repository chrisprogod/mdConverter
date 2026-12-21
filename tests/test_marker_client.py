"""Tests for wait_for_result. They fake Datalab's responses and the clock, so no network or waiting."""

import itertools

import httpx
import pytest

from backend.marker_client import MarkerError, MarkerTimeout, wait_for_result

CHECK_URL = "https://www.datalab.to/api/v1/convert/req_123"


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def time(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


def client_returning(bodies, status_code=200):
    """An httpx client whose GETs return each JSON body in turn."""
    bodies = iter(bodies)
    transport = httpx.MockTransport(lambda request: httpx.Response(status_code, json=next(bodies)))
    return httpx.Client(transport=transport)


def poll(bodies, timeout=300.0, status_code=200):
    clock = FakeClock()
    seen = []
    markdown = wait_for_result(
        client_returning(bodies, status_code),
        CHECK_URL,
        seen.append,
        poll_interval=2.0,
        timeout=timeout,
        sleep=clock.sleep,
        clock=clock.time,
    )
    return markdown, seen


def test_returns_markdown_and_reports_progress():
    markdown, seen = poll([
        {"status": "processing", "progress_percent": 10},
        {"status": "processing", "progress_percent": 60},
        {"status": "complete", "success": True, "markdown": "# Hello"},
    ])
    assert markdown == "# Hello"
    assert seen == [10, 60]


def test_progress_can_be_none():
    markdown, seen = poll([
        {"status": "processing", "progress_percent": None},
        {"status": "complete", "markdown": "ok"},
    ])
    assert markdown == "ok"
    assert seen == [None]


def test_failed_status_raises_with_error_text():
    with pytest.raises(MarkerError, match="bad pdf"):
        poll([{"status": "failed", "success": False, "error": "bad pdf"}])


def test_complete_without_markdown_raises():
    with pytest.raises(MarkerError):
        poll([{"status": "complete", "markdown": None}])


def test_gives_up_after_timeout():
    forever_processing = itertools.repeat({"status": "processing", "progress_percent": 5})
    with pytest.raises(MarkerTimeout):
        poll(forever_processing, timeout=10.0)


def test_http_error_is_not_swallowed():
    with pytest.raises(httpx.HTTPStatusError):
        poll([{"detail": "server exploded"}], status_code=500)
