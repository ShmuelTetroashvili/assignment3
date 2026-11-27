"""MIME decoding, HTML-to-text sanitization, and header helpers for Gmail."""

from __future__ import annotations

import base64
from email.utils import parseaddr
import html
import re
from typing import Any

from googleapiclient.errors import HttpError

_STYLE_SCRIPT_RE = re.compile(r"(?is)<(style|script)\b[^>]*>.*?</\1>")
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_WANTED_HEADERS = {"from", "to", "cc", "subject", "date", "message-id"}


def validate_in_reply_to(raw: str) -> str:
    """Validate an optional RFC 2822 Message-ID header for threaded replies."""
    clean = (raw or "").strip()
    if "\r" in clean or "\n" in clean:
        raise ValueError("in_reply_to must not contain newline characters.")
    return clean


def validate_address_list(raw: str, field_name: str) -> str:
    """Validate one or more comma-separated email addresses."""
    parts = [item.strip() for item in raw.split(",") if item.strip()]
    if not parts:
        raise ValueError(f"{field_name} must contain a valid email address.")
    for item in parts:
        _, addr = parseaddr(item)
        if not _EMAIL_RE.match(addr):
            raise ValueError(f"{field_name} contains an invalid email address: '{item}'.")
    return ", ".join(parts)


def format_gmail_http_error(exc: HttpError, action: str) -> RuntimeError:
    """Convert a Gmail HttpError into a clear, secret-free RuntimeError."""
    status = getattr(exc.resp, "status", None)
    if status == 403:
        return RuntimeError(
            f"Gmail permission denied (HTTP 403) while attempting to {action}. "
            "Ensure token.json in GOOGLE_PRIVATE_DIR includes gmail.readonly "
            "and gmail.compose scopes."
        )
    if status == 404:
        return RuntimeError(f"Gmail resource not found (HTTP 404) while attempting to {action}.")
    return RuntimeError(f"Gmail API error (HTTP {status or 'unknown'}) while attempting to {action}.")


def extract_headers(headers: list[dict[str, str]] | None) -> dict[str, str]:
    """Map selected RFC 2822 header names (lowercased) to their values."""
    parsed: dict[str, str] = {}
    for item in headers or []:
        name = (item.get("name") or "").lower()
        if name in _WANTED_HEADERS and name not in parsed:
            parsed[name] = item.get("value") or ""
    return parsed


def decode_base64url(data: str) -> str:
    """Decode Gmail base64url-encoded payload bytes into UTF-8 text."""
    padded = data + "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8", errors="replace")


def strip_html(raw_html: str) -> str:
    """Convert HTML email bodies to clean plain text without style/script noise."""
    cleaned = _STYLE_SCRIPT_RE.sub("", raw_html)
    cleaned = re.sub(r"(?i)<br\s*/?>", "\n", cleaned)
    cleaned = re.sub(r"(?i)</p\s*>", "\n\n", cleaned)
    cleaned = _HTML_TAG_RE.sub("", cleaned)
    cleaned = html.unescape(cleaned)
    cleaned = _MULTI_NEWLINE_RE.sub("\n\n", cleaned)
    return cleaned.strip()


def extract_body_and_attachments(
    payload: dict[str, Any] | None,
) -> tuple[str, list[dict[str, Any]]]:
    """Walk MIME parts to extract plain-text body and attachment metadata."""
    plain_parts: list[str] = []
    html_parts: list[str] = []
    attachments: list[dict[str, Any]] = []

    def _walk(part: dict[str, Any]) -> None:
        mime_type = (part.get("mimeType") or "").lower()
        filename = part.get("filename") or ""
        body = part.get("body") or {}

        if filename:
            attachments.append(
                {
                    "filename": filename,
                    "mime_type": mime_type or "application/octet-stream",
                    "size_bytes": body.get("size", 0),
                }
            )

        data = body.get("data")
        if data and not filename:
            decoded = decode_base64url(data)
            if mime_type == "text/plain":
                plain_parts.append(decoded)
            elif mime_type == "text/html":
                html_parts.append(decoded)
            elif not part.get("parts"):
                plain_parts.append(decoded)

        for child in part.get("parts") or []:
            if isinstance(child, dict):
                _walk(child)

    if isinstance(payload, dict):
        _walk(payload)

    if plain_parts:
        body_text = "\n\n".join(p.strip() for p in plain_parts if p.strip())
    elif html_parts:
        body_text = "\n\n".join(strip_html(p) for p in html_parts if p.strip())
    else:
        body_text = ""

    return body_text, attachments
