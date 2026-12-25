"""Shared HTTP helper for public, key-less data sources."""

from __future__ import annotations

import os
from typing import Any, Optional

import requests

USER_AGENT = os.environ.get(
    "HOSTPRICE_USER_AGENT",
    "HostPriceRadar/1.0 (https://github.com/hhinam30-bot/hostprice-radar; contact via GitHub)",
)
DEFAULT_TIMEOUT = float(os.environ.get("HOSTPRICE_HTTP_TIMEOUT", "15"))
DEFAULT_HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "application/json, text/plain, */*",
    "Accept-Encoding": "gzip, deflate",
}

_session = requests.Session()
_session.headers.update(DEFAULT_HEADERS)


def get_json(url: str, params: Optional[dict[str, Any]] = None, timeout: Optional[float] = None) -> Any:
    """GET a JSON document. Raises requests.RequestException on transport/HTTP errors."""
    response = _session.get(url, params=params, timeout=timeout or DEFAULT_TIMEOUT)
    response.raise_for_status()
    return response.json()
