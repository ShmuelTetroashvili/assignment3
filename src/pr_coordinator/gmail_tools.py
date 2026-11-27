"""Gmail operations for pr-coordinator (read-only + draft creation only).

This module intentionally does NOT implement email sending or deletion.
"""

from __future__ import annotations

import base64
from email.message import EmailMessage
from typing import Any

from googleapiclient.errors import HttpError

from pr_coordinator.gmail_parser import (
    extract_body_and_attachments, extract_headers,
    format_gmail_http_error, validate_address_list, validate_in_reply_to,
)

MAX_SEARCH_RESULTS = 25


def search_emails_impl(service: Any, query: str, max_results: int = 10) -> dict[str, Any]:
    """Search Gmail messages and return metadata summaries."""
    if isinstance(max_results, bool) or not isinstance(max_results, int) or max_results < 1:
        raise ValueError("max_results must be a positive integer (1 to 25).")
    clamped_max = min(max_results, MAX_SEARCH_RESULTS)
    clean_query = (query or "").strip()

    try:
        response = service.users().messages().list(userId="me", q=clean_query, maxResults=clamped_max).execute()
    except HttpError as exc:
        raise format_gmail_http_error(exc, "search emails") from exc

    messages: list[dict[str, Any]] = []
    for stub in response.get("messages") or []:
        msg_id = stub.get("id")
        if not msg_id:
            continue
        try:
            detail = service.users().messages().get(
                userId="me", id=msg_id, format="metadata", metadataHeaders=["From", "To", "Subject", "Date"]
            ).execute()
        except HttpError as exc:
            raise format_gmail_http_error(exc, f"fetch metadata for message {msg_id}") from exc

        headers = extract_headers((detail.get("payload") or {}).get("headers"))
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

    return {"query": clean_query, "count": len(messages), "messages": messages}


def read_email_impl(service: Any, message_id: str) -> dict[str, Any]:
    """Read a full Gmail message by ID, including its RFC 2822 Message-ID header."""
    clean_id = (message_id or "").strip()
    if not clean_id:
        raise ValueError("message_id must be a non-empty string.")
    try:
        detail = service.users().messages().get(userId="me", id=clean_id, format="full").execute()
    except HttpError as exc:
        raise format_gmail_http_error(exc, f"read message {clean_id}") from exc

    payload = detail.get("payload") or {}
    headers = extract_headers(payload.get("headers"))
    body_text, attachments = extract_body_and_attachments(payload)
    return {
        "message_id": detail.get("id", clean_id),
        "thread_id": detail.get("threadId", ""),
        "message_id_header": headers.get("message-id", ""),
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


def create_draft_impl(
    service: Any,
    to: str,
    subject: str,
    body: str,
    thread_id: str = "",
    cc: str = "",
    in_reply_to: str = "",
) -> dict[str, Any]:
    """Create a Gmail draft email only (never sends). Supports threading and CC."""
    clean_to = validate_address_list(to or "", "to")
    clean_subject = (subject or "").strip()
    clean_thread = (thread_id or "").strip()
    clean_cc = validate_address_list(cc, "cc") if (cc or "").strip() else ""
    clean_reply_to = validate_in_reply_to(in_reply_to)
    if not clean_subject:
        raise ValueError("subject must be a non-empty string.")

    message = EmailMessage()
    message["To"] = clean_to
    if clean_cc:
        message["Cc"] = clean_cc
    message["Subject"] = clean_subject
    if clean_reply_to:
        message["In-Reply-To"] = clean_reply_to
        message["References"] = clean_reply_to
    message.set_content(body or "")

    encoded_raw = base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")
    draft_payload: dict[str, Any] = {"message": {"raw": encoded_raw}}
    if clean_thread:
        draft_payload["message"]["threadId"] = clean_thread

    try:
        draft = service.users().drafts().create(userId="me", body=draft_payload).execute()
    except HttpError as exc:
        raise format_gmail_http_error(exc, "create email draft") from exc

    draft_msg = draft.get("message") or {}
    return {
        "status": "draft_created",
        "sent": False,
        "draft_id": draft.get("id", ""),
        "message_id": draft_msg.get("id", ""),
        "thread_id": draft_msg.get("threadId", clean_thread),
        "in_reply_to": clean_reply_to,
        "to": clean_to,
        "cc": clean_cc,
        "subject": clean_subject,
    }
