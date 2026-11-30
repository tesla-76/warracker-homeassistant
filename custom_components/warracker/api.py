"""Async client for the Warracker REST API (JWT bearer, read-only).

Warracker has no API keys: the client signs in with a username/password and
keeps the returned JWT in memory. The token is bound to a session row and
expires after ``JWT_EXPIRATION_HOURS`` (24h by default), so the coordinator
re-logs in when a call answers 401.

``/api/auth/logout`` is never called: it deletes *every* session of the user,
including the browser one.
"""

from __future__ import annotations

import logging
import ssl
from typing import Any
from urllib.parse import urlparse, urlunparse

import aiohttp

from .const import (
    API_LOGIN,
    API_PREFERENCES,
    API_STATISTICS,
    DEFAULT_TIMEOUT_SECONDS,
    LOGIN_LOCKOUT_SECONDS,
)
from .exceptions import (
    WarrackerAuthError,
    WarrackerConnectionError,
    WarrackerError,
    WarrackerRateLimitError,
    WarrackerSignInDisabledError,
)

_LOGGER = logging.getLogger(__name__)

USER_AGENT = "HomeAssistant-Warracker/0.1.0"


def normalize_base_url(raw: str) -> str:
    """Normalize user input to ``http(s)://host[:port]`` without trailing slash.

    Accepts a bare host, and strips a pasted ``/api`` suffix so the endpoint
    paths are not doubled.
    """
    value = (raw or "").strip().rstrip("/")
    if not value:
        return value
    if "://" not in value:
        value = f"http://{value}"

    parsed = urlparse(value)
    path = parsed.path.rstrip("/")
    if path.lower().endswith("/api"):
        path = path[:-4]
    cleaned = parsed._replace(path=path, params="", query="", fragment="")
    return urlunparse(cleaned).rstrip("/")


def base_url_host(base_url: str) -> str:
    """Return ``host[:port]`` for identifiers and device names."""
    parsed = urlparse(normalize_base_url(base_url))
    return parsed.netloc or base_url


def _message_from_body(body: Any) -> str:
    """Extract the human-readable error Warracker returns (message or error)."""
    if isinstance(body, dict):
        for key in ("message", "error"):
            value = body.get(key)
            if isinstance(value, str) and value:
                return value
    return ""


class WarrackerApi:
    """Thin Warracker API wrapper with a single shared session."""

    def __init__(
        self,
        base_url: str,
        username: str = "",
        password: str = "",
        verify_ssl: bool = True,
    ) -> None:
        self.base_url = normalize_base_url(base_url)
        self.username = username
        self.password = password
        # aiohttp verifies by default; opt out only via explicit UI flag.
        self.verify_ssl: bool | ssl.SSLContext = (
            verify_ssl if verify_ssl else ssl._create_unverified_context()  # noqa: SLF001
        )
        self.token: str | None = None
        self.user: dict[str, Any] = {}
        self._session: aiohttp.ClientSession | None = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            timeout = aiohttp.ClientTimeout(total=DEFAULT_TIMEOUT_SECONDS)
            connector = aiohttp.TCPConnector(limit=4)
            self._session = aiohttp.ClientSession(
                timeout=timeout,
                connector=connector,
                headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            )
        return self._session

    async def async_close(self) -> None:
        if self._session is not None and not self._session.closed:
            await self._session.close()

    async def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: dict[str, Any] | None = None,
        auth: bool = True,
    ) -> Any:
        session = await self._get_session()
        headers: dict[str, str] = {}
        if auth:
            if not self.token:
                raise WarrackerAuthError("No token available")
            headers["Authorization"] = f"Bearer {self.token}"
        try:
            async with session.request(
                method,
                self.base_url + path,
                json=json_body,
                headers=headers,
                ssl=self.verify_ssl,
            ) as resp:
                body: Any = None
                if "json" in resp.content_type:
                    try:
                        body = await resp.json()
                    except ValueError:
                        body = None
                text = "" if body is not None else (await resp.text())[:300]

                if resp.status == 401:
                    raise WarrackerAuthError(
                        _message_from_body(body) or f"HTTP 401 for {path}"
                    )
                if resp.status == 403:
                    message = _message_from_body(body) or text
                    if "single sign-on" in message.lower():
                        raise WarrackerSignInDisabledError(message)
                    raise WarrackerAuthError(message or f"HTTP 403 for {path}")
                if resp.status == 429:
                    retry = resp.headers.get("Retry-After")
                    try:
                        retry_after = int(retry) if retry else LOGIN_LOCKOUT_SECONDS
                    except ValueError:
                        retry_after = LOGIN_LOCKOUT_SECONDS
                    raise WarrackerRateLimitError(
                        _message_from_body(body) or "Too many failed login attempts",
                        retry_after=retry_after,
                    )
                if resp.status >= 400:
                    raise WarrackerError(
                        _message_from_body(body)
                        or f"HTTP {resp.status} for {path}: {text}"
                    )
                return body if body is not None else text
        except (WarrackerError, WarrackerAuthError):
            raise
        except TimeoutError as err:
            raise WarrackerConnectionError(f"Timeout for {path}") from err
        except aiohttp.ClientError as err:
            raise WarrackerConnectionError(
                f"Connection failed for {path}: {err}"
            ) from err

    async def async_login(
        self, username: str | None = None, password: str | None = None
    ) -> dict[str, Any]:
        """Sign in and keep the JWT in memory. Returns the user object."""
        user = username if username is not None else self.username
        secret = password if password is not None else self.password
        data = await self._request(
            "POST",
            API_LOGIN,
            json_body={"username": user, "password": secret},
            auth=False,
        )
        if not isinstance(data, dict) or not data.get("token"):
            raise WarrackerAuthError("Login response did not contain a token")

        self.token = str(data["token"])
        self.user = data.get("user") or {}
        self.username = user
        self.password = secret
        return self.user

    async def async_get_preferences(self) -> dict[str, Any]:
        data = await self._request("GET", API_PREFERENCES)
        return data if isinstance(data, dict) else {}

    async def async_get_statistics(self) -> dict[str, Any]:
        data = await self._request("GET", API_STATISTICS)
        if not isinstance(data, dict):
            raise WarrackerError("Unexpected statistics payload")
        return data

    async def async_validate(self, username: str, password: str) -> dict[str, Any]:
        """Log in and probe one authenticated call. Returns the user object."""
        user = await self.async_login(username, password)
        await self.async_get_preferences()
        return user
