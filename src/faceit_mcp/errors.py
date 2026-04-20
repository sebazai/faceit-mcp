"""Exceptions raised by the FACEIT API client."""

from __future__ import annotations


class FaceitAPIError(RuntimeError):
    """Raised when the FACEIT API returns a non-2xx response or the client fails."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        url: str | None = None,
        body: object | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.url = url
        self.body = body
