"""OAuth backend — hands a command a fresh access token for a shared sign-in provider.

Usage in extracted Pantry packages (with ``AuthenticationConfig(type="oauth",
provider="google", scopes=[...])``):
    from jarvis_command_sdk import get_access_token

    token = get_access_token("google")
    if token is None:
        ...   # not signed in (or no host) — ask the person to connect Google

The host signs each person in once per provider, stores and refreshes the tokens,
and registers a backend via ``set_oauth_backend()`` that answers for the person the
command runs for. When none is registered, or the backend raises,
``get_access_token()`` logs and returns None. It never raises.

``get_access_token_info(provider)`` (0.36.0) returns the token with whose it is,
``{"token": ..., "account": ...}`` or None: ``account`` is ``"home"`` for the
household's shared sign-in, the asking person as the host names them, or None when
the backend can't tell.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod

_log = logging.getLogger(__name__)


class OAuthBackend(ABC):
    """Abstract backend the host runtime implements."""

    @abstractmethod
    def access_token(self, provider: str) -> str | None: ...
    # A fresh access token for ``provider`` ("google", "microsoft"), or None.

    def access_token_info(self, provider: str) -> dict | None:
        # Override to report whose token it is; the default knows only the token.
        token = self.access_token(provider)
        return None if token is None else {"token": token, "account": None}


# Global backend instance, set by the host runtime at startup.
_backend: OAuthBackend | None = None


def set_oauth_backend(backend: OAuthBackend | None) -> None:
    """Register the OAuth backend. Called once by the host runtime."""
    global _backend
    _backend = backend


def get_oauth_backend() -> OAuthBackend | None:
    """Get the current OAuth backend (for internal use)."""
    return _backend


def get_access_token(provider: str) -> str | None:
    """A fresh access token for the shared ``provider``, or None."""
    if _backend is None:
        _log.debug("get_access_token: no OAuth backend registered")
        return None
    try:
        return _backend.access_token(provider)
    except Exception as e:
        _log.warning("get_access_token: OAuth backend failed: %s", e)
        return None


def get_access_token_info(provider: str) -> dict | None:
    """``{"token", "account"}`` for the shared ``provider``, or None."""
    if _backend is None:
        _log.debug("get_access_token_info: no OAuth backend registered")
        return None
    try:
        return _backend.access_token_info(provider)
    except Exception as e:
        _log.warning("get_access_token_info: OAuth backend failed: %s", e)
        return None
