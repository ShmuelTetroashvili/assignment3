"""Tests for Gmail tools, HTML sanitization, draft threading, and PR inquiry triage."""

from __future__ import annotations

import base64
from unittest.mock import MagicMock

from googleapiclient.errors import HttpError
import pytest

from pr_coordinator.gmail_parser import strip_html
from pr_coordinator.gmail_tools import create_draft_impl, read_email_impl, search_emails_impl
from pr_coordinator.pr_tools import find_press_inquiries_impl


def _b64url(text: str) -> str:
    return base64.urlsafe_b64encode(text.encode("utf-8")).decode("ascii")


def _make_http_error(status: int) -> HttpError:
    resp = MagicMock()
    resp.status = status
    resp.reason = "Error"
    return HttpError(resp=resp, content=b'{"error": {"message": "test"}}')


class TestGmailAndPrTools:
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
                "headers": [{"name": "Subject", "value": "Embargo details"}],
                "parts": [
                    {"mimeType": "text/plain", "body": {"data": _b64url("Here are the questions.")}},
                    {"mimeType": "application/pdf", "filename": "brief.pdf", "body": {"size": 2048}},
                ],
            },
        }
        result = read_email_impl(service, message_id="m2")
        assert "Here are the questions." in result["body"]
        assert result["attachments"][0]["filename"] == "brief.pdf"

    def test_create_draft_supports_thread_id_and_never_sends(self) -> None:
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
        )
        assert result["sent"] is False
        assert result["thread_id"] == "thr-77"
        sent_body = drafts.create.call_args.kwargs["body"]
        assert sent_body["message"]["threadId"] == "thr-77"
        drafts.send.assert_not_called()
        service.users.return_value.messages.return_value.send.assert_not_called()

    def test_find_press_inquiries_prioritizes_embargo_and_classifies(self) -> None:
        from pr_coordinator.pr_tools import PR_SEARCH_TERMS

        assert '\\"' not in PR_SEARCH_TERMS
        assert PR_SEARCH_TERMS.count('"') % 2 == 0
        service = MagicMock()
        msgs = service.users.return_value.messages.return_value
        msgs.list.return_value.execute.return_value = {
            "messages": [{"id": "m1", "threadId": "t1"}, {"id": "m2", "threadId": "t2"}]
        }
        msgs.get.return_value.execute.side_effect = [
            {
                "id": "m1",
                "threadId": "t1",
                "snippet": "Brand partnership for winter campaign",
                "payload": {"headers": [{"name": "Subject", "value": "Campaign Collaboration"}]},
            },
            {
                "id": "m2",
                "threadId": "t2",
                "snippet": "Strict embargo deadline today at 17:00",
                "payload": {"headers": [{"name": "Subject", "value": "Embargo Press Release"}]},
            },
        ]
        result = find_press_inquiries_impl(service, days_back=7, max_results=5)
        assert result["count"] == 2
        assert result["high_urgency_count"] == 1
        assert result["inquiries"][0]["message_id"] == "m2"
        assert result["inquiries"][0]["category"] == "embargo"
        assert result["inquiries"][1]["category"] == "campaign_collaboration"

    def test_search_emails_403_has_clear_message(self) -> None:
        service = MagicMock()
        service.users.return_value.messages.return_value.list.return_value.execute.side_effect = (
            _make_http_error(403)
        )
        with pytest.raises(RuntimeError, match="HTTP 403"):
            search_emails_impl(service, query="press")
