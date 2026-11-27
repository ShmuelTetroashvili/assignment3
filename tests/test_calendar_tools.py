"""Tests for Google Calendar tools in the Asia/Jerusalem time zone."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import MagicMock
from zoneinfo import ZoneInfo

import pytest

from pr_coordinator.calendar_tools import (
    create_event_impl,
    find_free_slots_impl,
    list_events_impl,
)
from pr_coordinator.calendar_utils import TIMEZONE_NAME

TZ = ZoneInfo(TIMEZONE_NAME)


class TestCalendarTools:
    def test_list_events_paginates_and_uses_jerusalem_timezone(self) -> None:
        service = MagicMock()
        events_api = service.events.return_value
        events_api.list.return_value.execute.side_effect = [
            {
                "items": [
                    {
                        "id": "e1",
                        "summary": "Media Briefing",
                        "status": "confirmed",
                        "start": {"dateTime": "2026-11-27T11:00:00+02:00"},
                        "end": {"dateTime": "2026-11-27T12:00:00+02:00"},
                    },
                    {"id": "e2", "summary": "Cancelled Call", "status": "cancelled"},
                ],
                "nextPageToken": "page-2",
            },
            {
                "items": [
                    {
                        "id": "e3",
                        "summary": "Press Launch",
                        "status": "confirmed",
                        "start": {"dateTime": "2026-11-28T15:00:00+02:00"},
                        "end": {"dateTime": "2026-11-28T16:00:00+02:00"},
                    }
                ]
            },
        ]
        anchor = datetime(2026, 11, 26, 15, 0, tzinfo=TZ)
        result = list_events_impl(service, days_ahead=5, now=anchor)

        assert result["timezone"] == "Asia/Jerusalem"
        assert result["count"] == 2
        assert [e["title"] for e in result["events"]] == ["Media Briefing", "Press Launch"]
        assert events_api.list.call_count == 2
        assert events_api.list.call_args_list[1].kwargs["pageToken"] == "page-2"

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
        assert result["busy_blocks_count"] == 2
        assert result["free_slots_count"] == 1
        assert result["free_slots"][0]["start_local"] == "12:00"
        assert result["free_slots"][0]["end_local"] == "15:00"

    def test_find_free_slots_supports_custom_hours_and_validates(self) -> None:
        service = MagicMock()
        service.events.return_value.list.return_value.execute.return_value = {"items": []}
        result = find_free_slots_impl(
            service, date="2026-12-01", duration_minutes=60, workday_start="08:00", workday_end="20:00"
        )
        assert result["working_hours"] == "08:00-20:00"
        assert result["free_slots"][0]["duration_minutes"] == 720
        with pytest.raises(ValueError, match="workday_end"):
            find_free_slots_impl(service, date="2026-12-01", workday_start="18:00", workday_end="09:00")

    def test_create_event_converts_naive_and_utc_to_jerusalem(self) -> None:
        service = MagicMock()
        service.events.return_value.insert.return_value.execute.return_value = {
            "id": "evt-42",
            "summary": "Podcast Interview",
            "start": {"dateTime": "2026-11-27T14:00:00+02:00"},
            "end": {"dateTime": "2026-11-27T14:45:00+02:00"},
        }
        result = create_event_impl(
            service,
            title="Podcast Interview",
            start="2026-11-27T12:00:00Z",
            end="2026-11-27T12:45:00Z",
            description="Prep talking points",
        )
        assert result["status"] == "event_created"
        inserted = service.events.return_value.insert.call_args.kwargs["body"]
        assert inserted["start"]["timeZone"] == "Asia/Jerusalem"
        assert inserted["start"]["dateTime"] == "2026-11-27T14:00:00+02:00"

    def test_create_event_rejects_end_before_start(self) -> None:
        with pytest.raises(ValueError, match="strictly after"):
            create_event_impl(
                MagicMock(),
                title="Bad Event",
                start="2026-11-27T15:00:00",
                end="2026-11-27T14:00:00",
            )
