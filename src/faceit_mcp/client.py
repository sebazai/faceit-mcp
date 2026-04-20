"""Thin async HTTP client for the FACEIT Data API v4."""

from __future__ import annotations

from typing import Any, Mapping

import httpx

from .config import Settings, load_settings
from .errors import FaceitAPIError


_client: httpx.AsyncClient | None = None
_settings: Settings | None = None


def _get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = load_settings()
    return _settings


def _get_client() -> httpx.AsyncClient:
    """Return a lazily-initialised shared AsyncClient."""
    global _client
    if _client is None:
        settings = _get_settings()
        headers = {"Accept": "application/json"}
        if settings.api_key:
            headers["Authorization"] = f"Bearer {settings.api_key}"
        _client = httpx.AsyncClient(
            base_url=settings.base_url,
            headers=headers,
            timeout=settings.timeout_seconds,
        )
    return _client


async def aclose() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


def _format_path(path: str, path_params: Mapping[str, Any] | None) -> str:
    if not path_params:
        return path
    try:
        return path.format(**path_params)
    except KeyError as exc:
        raise FaceitAPIError(
            f"Missing required path parameter: {exc.args[0]!r} for {path}",
        ) from exc


def _clean_query(query: Mapping[str, Any] | None) -> dict[str, Any] | None:
    if not query:
        return None
    cleaned: dict[str, Any] = {}
    for key, value in query.items():
        if value is None:
            continue
        if isinstance(value, bool):
            cleaned[key] = "true" if value else "false"
        elif isinstance(value, (list, tuple, set)):
            items = [str(v) for v in value if v is not None]
            if not items:
                continue
            cleaned[key] = ",".join(items)
        else:
            cleaned[key] = value
    return cleaned or None


async def request(
    method: str,
    path: str,
    *,
    path_params: Mapping[str, Any] | None = None,
    query: Mapping[str, Any] | None = None,
) -> Any:
    """Perform a FACEIT API request and return the parsed JSON body.

    Raises :class:`FaceitAPIError` on any non-2xx response or transport error,
    with a message tuned for an LLM caller (hints for 401/403/404/429).
    """
    settings = _get_settings()
    if not settings.api_key:
        raise FaceitAPIError(
            "FACEIT_API_KEY is not set. Create a server-side API key at "
            "https://developers.faceit.com and export it before starting the "
            "MCP server.",
        )

    url = _format_path(path, path_params)
    params = _clean_query(query)
    client = _get_client()

    try:
        response = await client.request(method, url, params=params)
    except httpx.HTTPError as exc:
        raise FaceitAPIError(
            f"HTTP transport error calling FACEIT API ({method} {url}): {exc}",
            url=url,
        ) from exc

    if response.is_success:
        if not response.content:
            return None
        try:
            return response.json()
        except ValueError:
            return response.text

    try:
        body: Any = response.json()
    except ValueError:
        body = response.text

    status = response.status_code
    hint = ""
    if status == 401:
        hint = (
            " The API key appears to be missing or invalid. "
            "Verify FACEIT_API_KEY is a server-side key from "
            "https://developers.faceit.com."
        )
    elif status == 403:
        hint = (
            " The key is valid but not allowed to access this resource. "
            "Check that your app has the correct scopes."
        )
    elif status == 404:
        hint = " The requested entity does not exist or is not visible to this key."
    elif status == 429:
        retry_after = response.headers.get("Retry-After")
        hint = (
            f" Rate limited; retry after {retry_after}s."
            if retry_after
            else " Rate limited; back off before retrying."
        )
    elif status == 503:
        hint = " FACEIT reports the endpoint is temporarily unavailable."

    raise FaceitAPIError(
        f"FACEIT API returned {status} for {method} {url}.{hint}",
        status_code=status,
        url=url,
        body=body,
    )
