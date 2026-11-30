"""Exceptions for the Warracker integration."""

from __future__ import annotations


class WarrackerError(Exception):
    """Base error for Warracker."""


class WarrackerConnectionError(WarrackerError):
    """Warracker is unreachable or timed out."""


class WarrackerAuthError(WarrackerError):
    """Warracker rejected the credentials or the token."""


class WarrackerSignInDisabledError(WarrackerAuthError):
    """Warracker runs OIDC-only and refuses password sign-in."""


class WarrackerRateLimitError(WarrackerError):
    """Too many failed logins for this account from this address."""

    def __init__(self, message: str, retry_after: int | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after
