"""JSON lookups against public catalogs (posters, covers). A missing image is never
worth failing a search for, so every error ends as an empty result."""

from urllib.parse import urlsplit

import httpx
import structlog

log = structlog.get_logger()


def get_json(url: str, params: dict) -> dict:
    try:
        with httpx.Client(timeout=8.0, headers={"User-Agent": "Misremember/0.1"}) as client:
            resp = client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
    except (httpx.HTTPError, ValueError) as exc:
        # Not str(exc): it contains the URL, and some of these APIs take the key there.
        status = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None
        log.warning(
            "http.lookup_failed",
            host=urlsplit(url).hostname,
            error=type(exc).__name__,
            status=status,
        )
        return {}
    return data if isinstance(data, dict) else {}
