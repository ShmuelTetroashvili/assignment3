"""Google OAuth credential loading and API client construction.

Reads credentials strictly from ``GOOGLE_PRIVATE_DIR``. Never copies credential
files into the project, never prints secrets, and never opens a browser.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

logger = logging.getLogger(__name__)

GOOGLE_PRIVATE_DIR_ENV = "GOOGLE_PRIVATE_DIR"
TOKEN_FILENAME = "token.json"


class GoogleAuthConfigError(RuntimeError):
    """Raised when Google credentials are missing, invalid, or cannot be refreshed."""


def get_private_dir() -> Path:
    """Resolve and validate the private Google credentials directory from env."""
    raw_path = os.environ.get(GOOGLE_PRIVATE_DIR_ENV, "").strip()
    if not raw_path:
        raise GoogleAuthConfigError(
            f"Environment variable {GOOGLE_PRIVATE_DIR_ENV} is not set. "
            "Set it to the directory containing token.json and the OAuth client file."
        )
    private_dir = Path(raw_path).expanduser()
    if not private_dir.is_dir():
        raise GoogleAuthConfigError(
            f"{GOOGLE_PRIVATE_DIR_ENV} does not point to an existing directory."
        )
    return private_dir


def find_client_secret_file(private_dir: Path) -> Path | None:
    """Locate a Google OAuth client secret JSON file inside ``private_dir``."""
    matches = sorted(private_dir.glob("client_secret*.json"))
    if matches:
        return matches[0]
    fallback = private_dir / "credentials.json"
    return fallback if fallback.is_file() else None


def _load_client_metadata(client_file: Path) -> dict[str, str]:
    """Extract OAuth client metadata without logging any secrets."""
    try:
        raw = json.loads(client_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise GoogleAuthConfigError(
            f"Unable to parse the Google OAuth client JSON file in {GOOGLE_PRIVATE_DIR_ENV}."
        ) from exc

    section = raw.get("installed") or raw.get("web") or raw
    if not isinstance(section, dict):
        return {}
    return {
        key: section[key]
        for key in ("client_id", "client_secret", "token_uri")
        if isinstance(section.get(key), str) and section[key]
    }


def load_credentials() -> Credentials:
    """Load and silently refresh Google OAuth credentials from ``GOOGLE_PRIVATE_DIR``."""
    private_dir = get_private_dir()
    token_path = private_dir / TOKEN_FILENAME
    if not token_path.is_file():
        raise GoogleAuthConfigError(
            f"{TOKEN_FILENAME} was not found in {GOOGLE_PRIVATE_DIR_ENV}. "
            "Generate token.json externally; this server never opens a browser."
        )

    try:
        token_data: dict[str, Any] = json.loads(token_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise GoogleAuthConfigError(
            f"Unable to read {TOKEN_FILENAME} from {GOOGLE_PRIVATE_DIR_ENV}."
        ) from exc

    if not isinstance(token_data, dict):
        raise GoogleAuthConfigError(
            f"{TOKEN_FILENAME} in {GOOGLE_PRIVATE_DIR_ENV} has an unexpected format."
        )

    client_file = find_client_secret_file(private_dir)
    if client_file and any(
        not token_data.get(k) for k in ("client_id", "client_secret", "token_uri")
    ):
        for key, value in _load_client_metadata(client_file).items():
            token_data.setdefault(key, value)

    creds = Credentials.from_authorized_user_info(token_data)
    if creds.expired:
        if not creds.refresh_token:
            raise GoogleAuthConfigError(
                "Stored Google OAuth token is expired and has no refresh token. "
                f"Re-authorize externally to update token.json in {GOOGLE_PRIVATE_DIR_ENV}."
            )
        try:
            creds.refresh(Request())
        except RefreshError as exc:
            raise GoogleAuthConfigError(
                "Failed to silently refresh the Google OAuth token. "
                f"Re-authorize externally to update token.json in {GOOGLE_PRIVATE_DIR_ENV}."
            ) from exc
        try:
            token_path.write_text(creds.to_json(), encoding="utf-8")
        except OSError:
            logger.warning("Refreshed token in memory but could not save %s.", TOKEN_FILENAME)

    if not creds.valid:
        raise GoogleAuthConfigError(
            "Google OAuth credentials are not valid. "
            f"Re-authorize externally to update token.json in {GOOGLE_PRIVATE_DIR_ENV}."
        )
    return creds


def get_gmail_service() -> Any:
    """Build an authenticated Gmail API v1 client."""
    return build("gmail", "v1", credentials=load_credentials(), cache_discovery=False)


def get_calendar_service() -> Any:
    """Build an authenticated Google Calendar API v3 client."""
    return build("calendar", "v3", credentials=load_credentials(), cache_discovery=False)
