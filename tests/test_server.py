"""Tests for the pr-coordinator MCP server, Google client loader, and tools."""

from __future__ import annotations

import asyncio
import base64
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import MagicMock, patch
from zoneinfo import ZoneInfo

from googleapiclient.errors import HttpError
import pytest

from pr_coordinator.calendar_tools import (
    TIMEZONE_NAME,
    create_event_impl,
    find_free_slots_impl,
    list_events_impl,
)
from pr_coordinator.gmail_tools import (
    create_draft_impl,
    read_email_impl,
    search_emails_impl,
)
from pr_coordinator.google_client import GoogleAuthConfigError, load_credentials
from pr_coordinator.server import mcp

TZ = ZoneInfo(TIMEZONE_NAME)


def _b64url(text: str) -> str:
    return base64.urlsafe_b64encode(text.encode("utf-8")).decode("ascii")


def _make_http_error(status: int) -> HttpError:
    resp = MagicMock()
    resp.status = status
    resp.reason = "Error"
    return HttpError(resp=resp, content=b'{"error": {"message": "test"}}')


class TestMcpRegistration:
    def test_server_name_and_exact_tool_set(self) -> None:
        assert mcp.name == "pr-coordinator"
        tools = asyncio.run(mcp.list_tools())
        names = {tool.name for tool in tools}
        expected = {
            "search_emails",
            "read_email",
            "find_press_inquiries",
            "create_draft",
            "list_events",
            "find_free_slots",
            "create_event",
        }
        assert names == expected

        for tool in tools:
            assert tool.description and len(tool.description.strip()) > 20
            # Ensure no send or delete tools are advertised.
            assert "delete" not in tool.name.lower()
            assert "send" not in tool.name.lower()

    def test_stdio_initialize_and_tools_list(self) -> None:
        init_req = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "pytest-client", "version": "1.0.0"},
            },
        }
        initialized_notif = {
            "jsonrpc": "2.0",
            "method": "notifications/initialized",
        }
        list_req = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/list",
            "params": {},
        }
        payload = (
            json.dumps(init_req)
            + "\n"
            + json.dumps(initialized_notif)
            + "\n"
            + json.dumps(list_req)
            + "\n"
        )

        proc = subprocess.run(
            [sys.executable, "-m", "pr_coordinator"],
            input=payload,
            text=True,
            capture_output=True,
            timeout=15,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr

        responses = [
            json.loads(line)
            for line in proc.stdout.splitlines()
            if line.strip()
        ]
        by_id = {msg["id"]: msg for msg in responses if "id" in msg}
        assert 1 in by_id and 2 in by_id
        assert by_id[1]["result"]["serverInfo"]["name"] == "pr-coordinator"
        tool_names = {t["name"] for t in by_id[2]["result"]["tools"]}
        assert tool_names == {
            "search_emails",
            "read_email",
            "find_press_inquiries",
            "create_draft",
            "list_events",
            "find_free_slots",
            "create_event",
        }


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

        client_file = tmp_path / "client_secret_test.json"
        client_file.write_text(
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
        token_file = tmp_path / "token.json"
        token_file.write_text(
            json.dumps(
                {
                    "token": "fake-access-token",
                    "refresh_token": "fake-refresh-token",
                    "expiry": "2099-01-01T00:00:00Z",
                    "scopes": ["https://www.googleapis.com/auth/calendar.events"],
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


class TestGmailTools:
    def test_search_emails_returns_summaries(self) -> None:
        service = MagicMock()
        messages_api = service.users.return_value.messages.return_value
        messages_api.list.return_value.execute.return_value = {
            "messages": [{"id": "m1", "threadId": "t1"}]
        }
        messages_api.get.return_value.execute.return_value = {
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
        assert result["messages"][0]["message_id"] == "m1"
        assert result["messages"][0]["subject"] == "Interview request"
        assert result["messages"][0]["from"] == "reporter@news.com"

    def test_read_email_decodes_multipart_and_attachments(self) -> None:
        service = MagicMock()
        messages_api = service.users.return_value.messages.return_value
        messages_api.get.return_value.execute.return_value = {
            "id": "m2",
            "threadId": "t2",
            "labelIds": ["INBOX"],
            "snippet": "Hello PR team",
            "payload": {
                "mimeType": "multipart/mixed",
                "headers": [
                    {"name": "From", "value": "editor@press.org"},
                    {"name": "Subject", "value": "Embargo details"},
                ],
                "parts": [
                    {
                        "mimeType": "text/plain",
                        "body": {"data": _b64url("Hello PR team,\nHere are the questions.")},
                    },
                    {
                        "mimeType": "application/pdf",
                        "filename": "brief.pdf",
                        "body": {"size": 2048},
                    },
                ],
            },
        }

        result = read_email_impl(service, message_id="m2")
        assert result["subject"] == "Embargo details"
        assert "Here are the questions." in result["body"]
        assert result["attachments"] == [
            {"filename": "brief.pdf", "mime_type": "application/pdf", "size_bytes": 2048}
        ]

    def test_create_draft_only_calls_drafts_create(self) -> None:
        service = MagicMock()
        drafts_api = service.users.return_value.drafts.return_value
        drafts_api.create.return_value.execute.return_value = {
            "id": "d123",
            "message": {"id": "m999"},
        }

        result = create_draft_impl(
            service,
            to="journalist@outlet.com",
            subject="Press Release Draft",
            body="Hi, sharing our upcoming announcement.",
        )

        assert result["status"] == "draft_created"
        assert result["sent"] is False
        assert result["draft_id"] == "d123"
        drafts_api.create.assert_called_once()
        drafts_api.send.assert_not_called()
        service.users.return_value.messages.return_value.send.assert_not_called()

    def test_search_emails_403_has_clear_message(self) -> None:
        service = MagicMock()
        service.users.return_value.messages.return_value.list.return_value.execute.side_effect = (
            _make_http_error(403)
        )
        with pytest.raises(RuntimeError, match="HTTP 403"):
            search_emails_impl(service, query="press")


class TestCalendarTools:
    def test_list_events_uses_jerusalem_timezone(self) -> None:
        service = MagicMock()
        events_api = service.events.return_value
        events_api.list.return_value.execute.return_value = {
            "items": [
                {
                    "id": "e1",
                    "summary": "Media Briefing",
                    "status": "confirmed",
                    "start": {"dateTime": "2026-11-27T11:00:00+02:00"},
                    "end": {"dateTime": "2026-11-27T12:00:00+02:00"},
                },
                {
                    "id": "e2",
                    "summary": "Cancelled Call",
                    "status": "cancelled",
                },
            ]
        }

        anchor = datetime(2026, 11, 26, 15, 0, tzinfo=TZ)
        result = list_events_impl(service, days_ahead=5, now=anchor)

        assert result["timezone"] == "Asia/Jerusalem"
        assert result["count"] == 1
        assert result["events"][0]["title"] == "Media Briefing"
        call_kwargs = events_api.list.call_args.kwargs
        assert call_kwargs["timeZone"] == "Asia/Jerusalem"

    def test_find_free_slots_merges_busy_and_ignores_transparent(self) -> None:
        service = MagicMock()
        service.events.return_value.list.return_value.execute.return_value = {
            "items": [
                {
                    "id": "b1",
                    "status": "confirmed",
                    "start": {"dateTime": "2026-11-27T09:30:00+02:00"},
                    "end": {"dateTime": "2026-11-27T11:00:00+02:00"},
                },
                {
                    "id": "b2",
                    "status": "confirmed",
                    "start": {"dateTime": "2026-11-27T10:30:00+02:00"},
                    "end": {"dateTime": "2026-11-27T12:00:00+02:00"},
                },
                {
                    "id": "free-reminder",
                    "status": "confirmed",
                    "transparency": "transparent",
                    "start": {"dateTime": "2026-11-27T13:00:00+02:00"},
                    "end": {"dateTime": "2026-11-27T14:00:00+02:00"},
                },
                {
                    "id": "b3",
                    "status": "confirmed",
                    "start": {"dateTime": "2026-11-27T15:00:00+02:00"},
                    "end": {"dateTime": "2026-11-27T17:45:00+02:00"},
                },
            ]
        }

        result = find_free_slots_impl(service, date="2026-11-27", duration_minutes=45)
        assert result["timezone"] == "Asia/Jerusalem"
        assert result["busy_blocks_count"] == 2
        # 09:00-09:30 is only 30m (<45m), 12:00-15:00 is 180m (>=45m), 17:45-18:00 is 15m (<45m)
        assert result["free_slots_count"] == 1
        slot = result["free_slots"][0]
        assert slot["start_local"] == "12:00"
        assert slot["end_local"] == "15:00"
        assert slot["duration_minutes"] == 180

    def test_create_event_interprets_naive_times_in_jerusalem(self) -> None:
        service = MagicMock()
        service.events.return_value.insert.return_value.execute.return_value = {
            "id": "evt-42",
            "summary": "Podcast Interview",
            "start": {"dateTime": "2026-11-27T14:00:00+02:00"},
            "end": {"dateTime": "2026-11-27T14:45:00+02:00"},
            "description": "Prep talking points",
            "htmlLink": "https://calendar.google.com/event?eid=42",
        }

        result = create_event_impl(
            service,
            title="Podcast Interview",
            start="2026-11-27T14:00:00",
            end="2026-11-27T14:45:00",
            description="Prep talking points",
        )

        assert result["status"] == "event_created"
        assert result["timezone"] == "Asia/Jerusalem"
        inserted_body = service.events.return_value.insert.call_args.kwargs["body"]
        assert inserted_body["start"]["timeZone"] == "Asia/Jerusalem"
        assert inserted_body["start"]["dateTime"] == "2026-11-27T14:00:00+02:00"
        assert inserted_body["end"]["dateTime"] == "2026-11-27T14:45:00+02:00"

    def test_create_event_rejects_end_before_start(self) -> None:
        service = MagicMock()
        with pytest.raises(ValueError, match="strictly after"):
            create_event_impl(
                service,
                title="Bad Event",
                start="2026-11-27T15:00:00",
                end="2026-11-27T14:00:00",
            )
