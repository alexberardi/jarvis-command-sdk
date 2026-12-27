"""Declarative authentication configuration for IJarvisCommand.

Commands declare what auth they need via AuthenticationConfig.
The mobile app reads this config and acts as a generic OAuth executor.
The node handles post-processing (e.g., creating long-lived tokens).
"""

from dataclasses import dataclass, field

# Built-in shared sign-in providers: Jarvis owns the client (or the user's own, in
# Advanced), signs each person in once and merges every package's scopes. A package
# names only the provider and its scopes; it reads the token with get_access_token().
SHARED_PROVIDERS: dict[str, str] = {"google": "Google", "microsoft": "Microsoft"}


@dataclass
class AuthenticationConfig:
    """Declarative OAuth config for commands that need external auth.

    Two modes:
    - External (Spotify, Google): authorize_url + exchange_url are full URLs.
      No discovery needed.
    - Local (HA): authorize_path + exchange_path are relative paths.
      discovery_port triggers a mobile network scan. Mobile assembles
      full URLs from discovered IP + paths.
    """

    __forge_hints__ = {
        "role": "Declares OAuth/auth requirements — the mobile app acts as a generic OAuth executor",
        "tips": [
            "For Google or Microsoft, declare only provider='google' or 'microsoft' and scopes; "
            "Jarvis owns the sign-in, and run() reads the token with get_access_token(provider)",
            "Commands sharing a provider (e.g., 'home_assistant') share auth state automatically",
            "For external OAuth (Spotify, Google): set authorize_url + exchange_url as full URLs",
            "For local discovery (HA): set authorize_path + exchange_path + discovery_port",
            "keys lists which values to extract from the token response (e.g., ['access_token'])",
            "Most commands don't need auth — only use when calling external APIs that require OAuth",
        ],
    }

    type: str                              # "oauth" (extensible to "api_key", "basic" later)
    provider: str                          # "home_assistant", "spotify" -- groups commands sharing auth
    # Required unless the provider is a shared one (SHARED_PROVIDERS):
    friendly_name: str = ""                # Display name for UI ("Home Assistant", "Spotify")
    client_id: str = ""                    # OAuth client ID
    keys: list[str] = field(default_factory=list)  # Keys to extract from token response: ["access_token"]

    # For external OAuth (full URLs known):
    authorize_url: str | None = None       # "https://accounts.spotify.com/authorize"
    exchange_url: str | None = None        # "https://accounts.spotify.com/api/token"

    # For local/discoverable OAuth (HA -- relative paths + discovery):
    authorize_path: str | None = None      # "/auth/authorize"
    exchange_path: str | None = None       # "/auth/token"
    discovery_port: int | None = None      # 8123
    discovery_probe_path: str | None = None  # "/api/"

    # OAuth extras:
    scopes: list[str] = field(default_factory=list)
    extra_authorize_params: dict[str, str] = field(default_factory=dict)
    extra_exchange_params: dict[str, str] = field(default_factory=dict)
    send_redirect_uri_in_exchange: bool = True
    supports_pkce: bool = False  # HA doesn't support PKCE, Spotify/Google do

    # Client secret (for Web Application OAuth — server-side flows).
    # When set, the token exchange includes client_secret instead of PKCE.
    client_secret: str | None = None

    # Native app redirect (iOS/Android): provider redirects directly to the app
    # via a custom URL scheme. Mobile catches it, extracts the code, and POSTs
    # to JCC's /exchange endpoint. No client_secret needed (PKCE only).
    native_redirect_uri: str | None = None

    # Background token refresh:
    requires_background_refresh: bool = False
    refresh_interval_seconds: int = 600  # 10 min (refresh when <10 min remaining)
    refresh_token_secret_key: str | None = None  # e.g. "GOOGLE_REFRESH_TOKEN"

    def __post_init__(self) -> None:
        if self.shared:
            self.friendly_name = self.friendly_name or SHARED_PROVIDERS[self.provider]
            return
        for name in ("friendly_name", "client_id"):
            if not getattr(self, name):
                raise ValueError(
                    f"AuthenticationConfig for provider {self.provider!r} needs {name} "
                    f"(only {', '.join(SHARED_PROVIDERS)} can omit it)"
                )

    @property
    def shared(self) -> bool:
        """A built-in shared provider with no client of the package's own."""
        return self.provider in SHARED_PROVIDERS and not self.client_id

    def to_dict(self) -> dict:
        """Serialize for settings snapshot (sent to mobile app)."""
        result: dict = {
            "type": self.type,
            "provider": self.provider,
            "friendly_name": self.friendly_name,
        }
        if self.shared:
            result["shared"] = True
        else:
            result["client_id"] = self.client_id
            result["keys"] = self.keys

        if self.authorize_url:
            result["authorize_url"] = self.authorize_url
        if self.exchange_url:
            result["exchange_url"] = self.exchange_url
        if self.authorize_path:
            result["authorize_path"] = self.authorize_path
        if self.exchange_path:
            result["exchange_path"] = self.exchange_path
        if self.discovery_port is not None:
            result["discovery_port"] = self.discovery_port
        if self.discovery_probe_path:
            result["discovery_probe_path"] = self.discovery_probe_path
        if self.scopes:
            result["scopes"] = self.scopes
        if self.extra_authorize_params:
            result["extra_authorize_params"] = self.extra_authorize_params
        if self.extra_exchange_params:
            result["extra_exchange_params"] = self.extra_exchange_params
        if not self.send_redirect_uri_in_exchange:
            result["send_redirect_uri_in_exchange"] = False
        if self.client_secret:
            result["client_secret"] = self.client_secret
        if self.supports_pkce:
            result["supports_pkce"] = True
        if self.native_redirect_uri:
            result["native_redirect_uri"] = self.native_redirect_uri

        return result


def validate_sign_ins(manifest: dict) -> list[str]:
    """Check a manifest's optional ``sign_ins`` list; returns errors (empty = ok).

    Each item is ``{provider: google|microsoft, setting: {key, value}}`` where ``setting``
    is optional and its ``key`` must be a user-scope secret the manifest declares.
    """
    sign_ins = manifest.get("sign_ins")
    if sign_ins is None:
        return []
    if not isinstance(sign_ins, list):
        return ["sign_ins must be a list"]
    user_keys = {
        s.get("key") for s in manifest.get("secrets") or []
        if isinstance(s, dict) and s.get("scope") == "user" and isinstance(s.get("key"), str)
    }
    errors: list[str] = []
    for i, item in enumerate(sign_ins):
        where = f"sign_ins[{i}]"
        if not isinstance(item, dict):
            errors.append(f"{where} must be an object")
            continue
        provider = item.get("provider")
        if not isinstance(provider, str) or provider not in SHARED_PROVIDERS:
            errors.append(f"{where}: unknown provider {provider!r} (one of {', '.join(SHARED_PROVIDERS)})")
        if "setting" not in item:
            continue
        setting = item["setting"]
        if not isinstance(setting, dict):
            errors.append(f"{where}.setting must be an object with key and value")
            continue
        key = setting.get("key")
        if not isinstance(key, str) or key not in user_keys:
            errors.append(f"{where}.setting: key {key!r} is not a user secret this package declares")
        if not isinstance(setting.get("value"), str):
            errors.append(f"{where}.setting: value must be a string")
    return errors
