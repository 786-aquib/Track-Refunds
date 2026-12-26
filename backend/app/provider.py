"""Retry a transient model failure once, within the caller's time budget."""
from time import monotonic, sleep

import httpx


def generate_content(url, *, timeout, **options):
    deadline = monotonic() + timeout
    for attempt in range(2):
        remaining = deadline - monotonic()
        try:
            response = httpx.post(url, timeout=max(.1, remaining / (2 - attempt)), **options)
        except (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError):
            if attempt or deadline - monotonic() < 1:
                raise
        else:
            if attempt or response.status_code not in (408, 500, 502, 503, 504):
                return response
            if response.headers.get("Retry-After") or deadline - monotonic() < 1:
                return response
        sleep(.35)
