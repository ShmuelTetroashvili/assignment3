"""Tests for external Google OAuth credential loading and silent token refresh."""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from pr_coordinator.google_client import GoogleAuthConfigError, load_credentials


class TestGoogleCredentialsLoader:
    def test_missing_env_var_raises(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("GOOGLE_PRIVATE_DIR", raising=False)
        with pytest.raises(GoogleAuthConfigError, match="GOOGLE_PRIVATE_DIR"):
            load_credentials()

    def test_missing_token_file_raises_without_browser(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("GOOGLE_PRIVATE_DIR", str(tmp_path))
        with pytest.raises(GoogleAuthConfigError, match="token.json"):
            load_credentials()

    def test_loads_token_and_merges_client_secret_metadata(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("GOOGLE_PRIVATE_DIR", str(tmp_path))
        (tmp_path / "client_secret_test.json").write_text(
            json.dumps(
                {
                    "installed": {
                        "client_id": "fake-client-id",
                        "client_secret": "fake-client-secret",
                        "token_uri": "https://oauth2.googleapis.com/token",
                    }
                }
            ),
            encoding="utf-8",
        )
        (tmp_path / "token.json").write_text(
            json.dumps(
                {
                    "token": "fake-access-token",
                    "refresh_token": "fake-refresh-token",
                    "expiry": "2099-01-01T00:00:00Z",
                    "scopes": ["https://www.googleapis.com/auth/calendar"],
                }
            ),
            encoding="utf-8",
        )

        creds = load_credentials()
        assert creds.valid
        assert creds.client_id == "fake-client-id"
        assert creds.token_uri == "https://oauth2.googleapis.com/token"

    def test_expired_token_refreshes_silently_in_private_dir(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("GOOGLE_PRIVATE_DIR", str(tmp_path))
        token_file = tmp_path / "token.json"
        token_file.write_text(
            json.dumps(
                {
                    "token": "expired-token",
                    "refresh_token": "fake-refresh-token",
                    "token_uri": "https://oauth2.googleapis.com/token",
                    "client_id": "fake-client-id",
                    "client_secret": "fake-client-secret",
                    "expiry": "2020-01-01T00:00:00Z",
                }
            ),
            encoding="utf-8",
        )

        def _fake_refresh(self, request):
            self.token = "refreshed-token"
            self.expiry = datetime(2099, 1, 1)

        with patch("google.oauth2.credentials.Credentials.refresh", _fake_refresh):
            creds = load_credentials()

        assert creds.valid
        saved = json.loads(token_file.read_text(encoding="utf-8"))
        assert saved["token"] == "refreshed-token"
