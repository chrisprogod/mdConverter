"""Talks to Datalab's Convert API (the successor of the deprecated /marker endpoint).

Flow: submit() uploads the file and gets back a check URL.
wait_for_result() polls that URL until the conversion is finished.
Docs: https://docs.datalab.to/api-reference/convert-document
"""

import time
from typing import Callable

import httpx

CONVERT_URL = "https://www.datalab.to/api/v1/convert"


class MarkerError(Exception):
    """The conversion failed or Datalab returned something unusable."""


class MarkerTimeout(MarkerError):
    """Datalab never said the conversion was complete in time."""


def submit(client: httpx.Client, data: bytes, filename: str, content_type: str) -> str:
    """Upload a file for conversion. Returns the URL to poll for the result."""
    resp = client.post(
        CONVERT_URL,
        files={"file": (filename, data, content_type)},
        data={"output_format": "markdown"},
    )
    resp.raise_for_status()
    body = resp.json()
    if body.get("success") is False:
        raise MarkerError(body.get("error") or "Datalab rejected the upload")
    return body["request_check_url"]


def wait_for_result(
    client: httpx.Client,
    check_url: str,
    on_progress: Callable[[int | None], None],
    poll_interval: float = 2.0,
    timeout: float = 300.0,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> str:
    """Poll check_url until the conversion finishes, and return the markdown.

    TODO(human): implement this polling loop.

    Each poll is a GET to check_url (the client already sends the API key).
    Call resp.raise_for_status(), then read resp.json(). The JSON has:
      - "status": "complete" when done. "failed" means it failed. Any other
        value means it's still running (the docs don't name that value).
      - "progress_percent": an int 0-100, or None when unavailable.
      - "markdown": the result (only when complete).
      - "error": a message (when it failed).

    Behaviour:
      1. status == "complete": return the markdown. If markdown is None,
         raise MarkerError, because "complete" with no output is still a failure.
      2. status == "failed": raise MarkerError with the "error" text.
      3. Anything else: call on_progress(progress_percent) (it may be None,
         pass it through as-is), then sleep(poll_interval) and poll again.

    Edge case: Datalab never finishes. Use clock() to note when you started.
    Once more than `timeout` seconds have passed, raise MarkerTimeout
    instead of polling forever.

    Use the sleep and clock parameters, not time.sleep/time.monotonic
    directly. The tests pass in a fake clock so they run instantly.
    """
    raise NotImplementedError("TODO(human): write the polling loop")
