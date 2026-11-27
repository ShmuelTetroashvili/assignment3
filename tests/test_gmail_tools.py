"""Tests for Gmail tools, HTML sanitization, email validation, and threaded drafts."""

from __future__ import annotations

import base64
from email import message_from_bytes
from unittest.mock import MagicMock

from googleapiclient.errors import HttpError
import pytest

from pr_coordinator.gmail_parser import strip_html
from pr_coordinator.gmail_tools import create_draft_impl, read_email_impl, search_emails_impl


def _b64url(text: str) -> str:
    return base64.urlsafe_b64encode(text.encode("utf-8")).decode("ascii")


def _make_http_error(status: int) -> HttpError:
    resp = MagicMock()
    resp.status = status
    resp.reason = "Error"
    return HttpError(resp=resp, content=b'{"error": {"message": "test"}}')


class TestGmailTools:
    def test_strip_html_removes_style_and_script_blocks(self) -> None:
        raw = (
            "<html><head><style>body { color: red; }</style>"
            "<script>alert('x')</script></head>"
            "<body><p>Hello PR team</p><br>Launch details.</body></html>"
        )
        cleaned = strip_html(raw)
        assert "Hello PR team" in cleaned
        assert "Launch details." in cleaned
        assert "color: red" not in cleaned
        assert "alert(" not in cleaned

    def test_search_emails_returns_summaries(self) -> None:
        service = MagicMock()
        msgs = service.users.return_value.messages.return_value
        msgs.list.return_value.execute.return_value = {"messages": [{"id": "m1", "threadId": "t1"}]}
        msgs.get.return_value.execute.return_value = {
            "id": "m1",
            "threadId": "t1",
            "snippet": "Press inquiry about launch",
            "payload": {
                "headers": [
                    {"name": "From", "value": "reporter@news.com"},
                    {"name": "To", "value": "pr@company.com"},
                    {"name": "Subject", "value": "Interview request"},
                    {"name": "Date", "value": "Thu, 26 Nov 2026 10:00:00 +0200"},
                ]
            },
        }
        result = search_emails_impl(service, query="from:reporter@news.com", max_results=5)
        assert result["count"] == 1
        assert result["messages"][0]["subject"] == "Interview request"

    def test_read_email_decodes_multipart_and_attachments(self) -> None:
        service = MagicMock()
        service.users.return_value.messages.return_value.get.return_value.execute.return_value = {
            "id": "m2",
            "threadId": "t2",
            "labelIds": ["INBOX"],
            "snippet": "Hello PR team",
            "payload": {
                "mimeType": "multipart/mixed",
                "headers": [
                    {"name": "Subject", "value": "Embargo details"},
                    {"name": "Message-ID", "value": "<msg-2@news.example.com>"},
                ],
                "parts": [
                    {"mimeType": "text/plain", "body": {"data": _b64url("Here are the questions.")}},
                    {"mimeType": "application/pdf", "filename": "brief.pdf", "body": {"size": 2048}},
                ],
            },
        }
        result = read_email_impl(service, message_id="m2")
        assert result["message_id_header"] == "<msg-2@news.example.com>"
        assert "Here are the questions." in result["body"]
        assert result["attachments"][0]["filename"] == "brief.pdf"

    def test_create_draft_supports_thread_id_cc_in_reply_to_and_never_sends(self) -> None:
        service = MagicMock()
        drafts = service.users.return_value.drafts.return_value
        drafts.create.return_value.execute.return_value = {
            "id": "d123",
            "message": {"id": "m999", "threadId": "thr-77"},
        }
        result = create_draft_impl(
            service,
            to="journalist@outlet.com",
            subject="Re: Campaign Collaboration",
            body="Tuesday at 11:00 works great.",
            thread_id="thr-77",
            cc="client@brand.co.il",
            in_reply_to="<orig-77@outlet.com>",
        )
        assert result["sent"] is False
        assert result["thread_id"] == "thr-77"
        assert result["cc"] == "client@brand.co.il"
        assert result["in_reply_to"] == "<orig-77@outlet.com>"
        sent_body = drafts.create.call_args.kwargs["body"]
        assert sent_body["message"]["threadId"] == "thr-77"
        decoded = message_from_bytes(base64.urlsafe_b64decode(sent_body["message"]["raw"]))
        assert decoded["Cc"] == "client@brand.co.il"
        assert decoded["In-Reply-To"] == "<orig-77@outlet.com>"
        assert decoded["References"] == "<orig-77@outlet.com>"
        drafts.send.assert_not_called()
        service.users.return_value.messages.return_value.send.assert_not_called()

    def test_create_draft_rejects_newline_in_reply_to(self) -> None:
        with pytest.raises(ValueError, match="in_reply_to"):
            create_draft_impl(
                MagicMock(), to="a@b.com", subject="Re: Hi", body="Ok", in_reply_to="<a@b>\r\nBcc: x@y.com"
            )

    @pytest.mark.parametrize("bad_to", ["", "@", "not-an-email", "a@b"])
    def test_create_draft_rejects_invalid_recipient(self, bad_to: str) -> None:
        with pytest.raises(ValueError, match="to"):
            create_draft_impl(MagicMock(), to=bad_to, subject="Test", body="Hi")

    def test_search_emails_403_has_clear_message(self) -> None:
        service = MagicMock()
        service.users.return_value.messages.return_value.list.return_value.execute.side_effect = (
            _make_http_error(403)
        )
        with pytest.raises(RuntimeError, match="HTTP 403"):
            search_emails_impl(service, query="press")
