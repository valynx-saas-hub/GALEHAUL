"""HTTP helper restricted to the approved upstream hosts."""

from __future__ import annotations

import json
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from trips.services.errors import AppError

ALLOWED_HOSTS = frozenset(
    {
        "api.mapbox.com",
        "api.open-meteo.com",
    }
)
DEFAULT_TIMEOUT_SECONDS = 12
USER_AGENT = "galehaul/1.0"
RETRYABLE_STATUS = frozenset({500, 502, 503, 504})


def get_json(url: str, *, timeout: int = DEFAULT_TIMEOUT_SECONDS) -> dict | list:
    host = urlparse(url).hostname
    if host not in ALLOWED_HOSTS:
        raise AppError(
            "upstream_blocked",
            "Refusing to call an unapproved upstream host.",
            status=500,
        )

    last_error: AppError | None = None
    for attempt in range(2):
        try:
            return _read_json(url, timeout=timeout)
        except AppError as exc:
            last_error = exc
            if attempt == 0 and _should_retry(exc):
                time.sleep(0.35)
                continue
            raise
    assert last_error is not None
    raise last_error


def _read_json(url: str, *, timeout: int) -> dict | list:
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8")
            return json.loads(raw)
    except HTTPError as exc:
        body = _error_body(exc)
        upstream_code = body.get("code") if isinstance(body, dict) else None
        if exc.code == 429:
            raise AppError(
                "upstream_rate_limited",
                "A weather or routing provider is rate limiting requests. Try again shortly.",
                status=503,
                retry_after=30,
                upstream_status=exc.code,
                upstream_code=str(upstream_code) if upstream_code else None,
            ) from exc
        if exc.code in {401, 403}:
            raise AppError(
                "upstream_auth",
                "The routing provider rejected the server credentials.",
                status=503,
                upstream_status=exc.code,
                upstream_code=str(upstream_code) if upstream_code else None,
            ) from exc
        raise AppError(
            "upstream_failed",
            "A weather or routing provider returned an error.",
            status=503,
            upstream_status=exc.code,
            upstream_code=str(upstream_code) if upstream_code else None,
        ) from exc
    except (URLError, TimeoutError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise AppError(
            "upstream_failed",
            "A weather or routing provider could not be reached.",
            status=503,
        ) from exc


def _should_retry(exc: AppError) -> bool:
    if exc.code == "upstream_rate_limited":
        return False
    if exc.upstream_status in RETRYABLE_STATUS:
        return True
    return exc.code == "upstream_failed" and exc.upstream_status is None


def _error_body(exc: HTTPError) -> dict:
    try:
        raw = exc.read().decode("utf-8")
        payload = json.loads(raw)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, AttributeError):
        return {}
    return payload if isinstance(payload, dict) else {}
