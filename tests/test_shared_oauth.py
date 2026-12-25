"""Shared sign-in providers (N1): built-in google/microsoft + the access-token backend."""
import logging

import pytest

import jarvis_command_sdk.oauth as oauth_mod
from jarvis_command_sdk import (
    SHARED_PROVIDERS,
    AuthenticationConfig,
    OAuthBackend,
    get_access_token,
    get_access_token_info,
    get_oauth_backend,
    set_oauth_backend,
)
from jarvis_command_sdk.forge import generate_spec


class TestSharedProviderConfig:
    def test_google_with_only_provider_and_scopes(self):
        auth = AuthenticationConfig(
            type="oauth", provider="google",
            scopes=["https://www.googleapis.com/auth/calendar.readonly"],
        )
        assert auth.shared
        assert auth.friendly_name == "Google"
        assert auth.to_dict() == {
            "type": "oauth",
            "provider": "google",
            "friendly_name": "Google",
            "shared": True,
            "scopes": ["https://www.googleapis.com/auth/calendar.readonly"],
        }

    def test_microsoft(self):
        d = AuthenticationConfig(type="oauth", provider="microsoft", scopes=["Mail.Read"]).to_dict()
        assert d["shared"] is True
        assert d["friendly_name"] == "Microsoft"
        assert "client_id" not in d and "keys" not in d and "authorize_url" not in d

    def test_builtin_provider_with_own_client_keeps_todays_form(self):
        auth = AuthenticationConfig(
            type="oauth", provider="google", friendly_name="Google Calendar",
            client_id="mine.apps.googleusercontent.com", keys=["access_token"],
            authorize_url="https://accounts.google.com/o/oauth2/v2/auth",
            exchange_url="https://oauth2.googleapis.com/token",
        )
        assert not auth.shared
        d = auth.to_dict()
        assert "shared" not in d
        assert d["client_id"] == "mine.apps.googleusercontent.com"
        assert d["exchange_url"] == "https://oauth2.googleapis.com/token"

    def test_other_provider_without_client_id_raises(self):
        with pytest.raises(ValueError, match="client_id"):
            AuthenticationConfig(type="oauth", provider="spotify", friendly_name="Spotify")

    def test_other_provider_without_friendly_name_raises(self):
        with pytest.raises(ValueError, match="friendly_name"):
            AuthenticationConfig(type="oauth", provider="spotify", client_id="abc", keys=["access_token"])

    def test_positional_form_still_works(self):
        auth = AuthenticationConfig("oauth", "spotify", "Spotify", "abc", ["access_token"])
        assert auth.to_dict() == {
            "type": "oauth", "provider": "spotify", "friendly_name": "Spotify",
            "client_id": "abc", "keys": ["access_token"],
        }

    def test_shared_refresh_is_left_to_the_host(self):
        from jarvis_command_sdk import CommandResponse, IJarvisCommand

        class Cmd(IJarvisCommand):
            command_name = "cal"
            description = "d"
            parameters = []
            required_secrets = []
            keywords = []
            authentication = AuthenticationConfig(type="oauth", provider="google", scopes=["s"])

            def generate_prompt_examples(self):
                return []

            def generate_adapter_examples(self):
                return []

            def run(self, request_info, **kwargs):
                return CommandResponse.success_response({})

        assert Cmd().refresh_token(refresh_token="r") is None

    def test_shared_providers_table(self):
        assert set(SHARED_PROVIDERS) == {"google", "microsoft"}

    def test_forge_spec_no_longer_requires_client_id(self):
        fields = generate_spec()["manifest_schema"]["fields"]["authentication"]["item_fields"]
        assert not fields["client_id"].get("required")
        assert not fields["friendly_name"].get("required")
        assert not fields["keys"].get("required")
        assert "google" in fields["provider"]["description"]


class _Fake(OAuthBackend):
    def __init__(self, token="tok") -> None:
        self.asked: list = []
        self.token = token

    def access_token(self, provider: str):
        self.asked.append(provider)
        return self.token


class _Raising(OAuthBackend):
    def access_token(self, provider: str):
        raise RuntimeError("store down")


@pytest.fixture(autouse=True)
def _reset_backend():
    oauth_mod._backend = None
    yield
    oauth_mod._backend = None


class TestAccessTokenBackend:
    def test_no_backend_returns_none(self, caplog):
        with caplog.at_level(logging.DEBUG, logger="jarvis_command_sdk.oauth"):
            assert get_access_token("google") is None
        assert "no OAuth backend" in caplog.text

    def test_backend_token_is_returned(self):
        fake = _Fake("ya29.abc")
        set_oauth_backend(fake)
        assert get_oauth_backend() is fake
        assert get_access_token("google") == "ya29.abc"
        assert fake.asked == ["google"]

    def test_backend_raising_returns_none(self, caplog):
        set_oauth_backend(_Raising())
        with caplog.at_level(logging.WARNING, logger="jarvis_command_sdk.oauth"):
            assert get_access_token("microsoft") is None
        assert "store down" in caplog.text


class _Home(_Fake):
    def access_token_info(self, provider: str):
        return {"token": "t", "account": "home"}


class TestAccessTokenInfo:
    def test_no_backend_returns_none(self, caplog):
        with caplog.at_level(logging.DEBUG, logger="jarvis_command_sdk.oauth"):
            assert get_access_token_info("google") is None
        assert "no OAuth backend" in caplog.text

    def test_backend_account_is_returned(self):
        set_oauth_backend(_Home())
        assert get_access_token_info("spotify") == {"token": "t", "account": "home"}

    def test_token_only_backend_has_no_account(self):
        set_oauth_backend(_Fake("ya29.abc"))
        assert get_access_token_info("google") == {"token": "ya29.abc", "account": None}
        set_oauth_backend(_Fake(None))
        assert get_access_token_info("google") is None

    def test_backend_raising_returns_none(self, caplog):
        set_oauth_backend(_Raising())
        with caplog.at_level(logging.WARNING, logger="jarvis_command_sdk.oauth"):
            assert get_access_token_info("microsoft") is None
        assert "store down" in caplog.text
