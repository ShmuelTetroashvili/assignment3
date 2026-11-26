"""Gmail operations for pr-coordinator (read-only + draft creation only).

This module intentionally does NOT implement email sending or deletion.
"""

from __future__ import annotations

import base64
from email.message import EmailMessage
import html
import re
from typing import Any

from googleapiclient.errors import HttpError

MAX_SEARCH_RESULTS = 100
_HTML_TAG_RE = re.compile(r"<[^>]+>")


def _format_http_error(exc: HttpError, action: str) -> RuntimeError:
    """Convert a Google API HttpError into a clear, secret-free RuntimeError."""
    status = getattr(exc.resp, "status", None)
    if status == 403:
        return RuntimeError(
            f"Gmail permission denied (HTTP 403) while attempting to {action}. "
            "Ensure token.json in GOOGLE_PRIVATE_DIR includes the required Gmail scope "
            "(for example, gmail.readonly for searching/reading and gmail.compose for drafts)."
        )
    if status == 404:
        return RuntimeError(f"Gmail resource not found (HTTP 404) while attempting to {action}.")
    return RuntimeError(
        f"Gmail API error (HTTP {status or 'unknown'}) while attempting to {action}."
    )


def _extract_headers(headers: list[dict[str, str]] | None) -> dict[str, str]:
    """Map selected RFC 2822 header names (lowercased) to their values."""
    wanted = {"from", "to", "cc", "subject", "date"}
    parsed: dict[str, str] = {}
    for item in headers or []:
        name = (item.get("name") or "").lower()
        if name in wanted and name not in parsed:
            parsed[name] = item.get("value") or ""
    return parsed


def _decode_base64url(data: str) -> str:
    """Decode Gmail base64url-encoded payload bytes into UTF-8 text."""
    padded = data + "=" * (-len(data) % 4)
    raw_bytes = base64.urlsafe_b64decode(padded.encode("ascii"))
    return raw_bytes.decode("utf-8", errors="replace")


def _strip_html(raw_html: str) -> str:
    """Convert basic HTML email bodies to readable plain text."""
    text = re.sub(r"(?i)<br\s*/?>", "\n", raw_html)
    text = re.sub(r"(?i)</p\s*>", "\n\n", text)
    text = _HTML_TAG_RE.sub("", text)
    return html.unescape(text).strip()


def _extract_body_and_attachments(
    payload: dict[str, Any] | None,
) -> tuple[str, list[dict[str, Any]]]:
    """Walk MIME parts to extract the best text body and attachment metadata."""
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
            decoded = _decode_base64url(data)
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
        body_text = "\n\n".join(_strip_html(p) for p in html_parts if p.strip())
    else:
        body_text = ""

    return body_text, attachments


def search_emails_impl(service: Any, query: str, max_results: int = 10) -> dict[str, Any]:
    """Search Gmail messages and return metadata summaries."""
    if not isinstance(max_results, int) or max_results < 1:
        raise ValueError("max_results must be a positive integer (1 to 100).")
    clamped_max = min(max_results, MAX_SEARCH_RESULTS)
    clean_query = (query or "").strip()

    try:
        response = (
            service.users()
            .messages()
            .list(userId="me", q=clean_query, maxResults=clamped_max)
            .execute()
        )
    except HttpError as exc:
        raise _format_http_error(exc, "search emails") from exc

    stubs = response.get("messages") or []
    messages: list[dict[str, Any]] = []

    for stub in stubs:
        msg_id = stub.get("id")
        if not msg_id:
            continue
        try:
            detail = (
                service.users()
                .messages()
                .get(
                    userId="me",
                    id=msg_id,
                    format="metadata",
                    metadataHeaders=["From", "To", "Subject", "Date"],
                )
                .execute()
            )
        except HttpError as exc:
            raise _format_http_error(exc, f"fetch metadata for message {msg_id}") from exc

        headers = _extract_headers((detail.get("payload") or {}).get("headers"))
        messages.append(
            {
                "message_id": detail.get("id", msg_id),
                "thread_id": detail.get("threadId", ""),
                "subject": headers.get("subject", "(No Subject)"),
                "from": headers.get("from", ""),
                "to": headers.get("to", ""),
                "date": headers.get("date", ""),
                "snippet": detail.get("snippet", ""),
            }
        )

    return {
        "query": clean_query,
        "count": len(messages),
        "messages": messages,
    }


def read_email_impl(service: Any, message_id: str) -> dict[str, Any]:
    """Read a full Gmail message by ID."""
    clean_id = (message_id or "").strip()
    if not clean_id:
        raise ValueError("message_id must be a non-empty string.")

    try:
        detail = (
            service.users()
            .messages()
            .get(userId="me", id=clean_id, format="full")
            .execute()
        )
    except HttpError as exc:
        raise _format_http_error(exc, f"read message {clean_id}") from exc

    payload = detail.get("payload") or {}
    headers = _extract_headers(payload.get("headers"))
    body_text, attachments = _extract_body_and_attachments(payload)

    return {
        "message_id": detail.get("id", clean_id),
        "thread_id": detail.get("threadId", ""),
        "subject": headers.get("subject", "(No Subject)"),
        "from": headers.get("from", ""),
        "to": headers.get("to", ""),
        "cc": headers.get("cc", ""),
        "date": headers.get("date", ""),
        "label_ids": detail.get("labelIds") or [],
        "snippet": detail.get("snippet", ""),
        "body": body_text,
        "attachments": attachments,
    }


def create_draft_impl(service: Any, to: str, subject: str, body: str) -> dict[str, Any]:
    """Create a Gmail draft email only (never sends)."""
    clean_to = (to or "").strip()
    clean_subject = (subject or "").strip()
    if not clean_to or "@" not in clean_to:
        raise ValueError("to must be a valid recipient email address.")
    if not clean_subject:
        raise ValueError("subject must be a non-empty string.")

    message = EmailMessage()
    message["To"] = clean_to
    message["Subject"] = clean_subject
    message.set_content(body or "")

    encoded_raw = base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")

    try:
        draft = (
            service.users()
            .drafts()
            .create(userId="me", body={"message": {"raw": encoded_raw}})
            .execute()
        )
    except HttpError as exc:
        raise _format_http_error(exc, "create email draft") from exc

    draft_msg = draft.get("message") or {}
    return {
        "status": "draft_created",
        "sent": False,
        "draft_id": draft.get("id", ""),
        "message_id": draft_msg.get("id", ""),
        "to": clean_to,
        "subject": clean_subject,
    }
