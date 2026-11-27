"""Google Calendar operations for pr-coordinator in the Asia/Jerusalem time zone.

This module intentionally does NOT implement event deletion.
"""

from __future__ import annotations

from datetime import date as dt_date
from datetime import datetime, time, timedelta
from typing import Any

from googleapiclient.errors import HttpError

from pr_coordinator.calendar_utils import (
    TIMEZONE_NAME, TZ, event_to_busy_interval, fetch_calendar_items,
    format_calendar_http_error, format_event, merge_intervals, parse_hhmm, parse_iso_datetime,
)


def _make_slot(start_dt: datetime, end_dt: datetime) -> dict[str, Any]:
    return {
        "start": start_dt.isoformat(),
        "end": end_dt.isoformat(),
        "start_local": start_dt.strftime("%H:%M"),
        "end_local": end_dt.strftime("%H:%M"),
        "duration_minutes": int((end_dt - start_dt).total_seconds() // 60),
    }


def list_events_impl(
    service: Any,
    days_ahead: int = 7,
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    """List upcoming events on the primary calendar for the next ``days_ahead`` days."""
    if isinstance(days_ahead, bool) or not isinstance(days_ahead, int) or not 1 <= days_ahead <= 365:
        raise ValueError("days_ahead must be an integer between 1 and 365.")
    anchor = (now or datetime.now(TZ)).astimezone(TZ)
    window_end = anchor + timedelta(days=days_ahead)
    items = fetch_calendar_items(service, anchor, window_end, "list calendar events")
    events = [format_event(item) for item in items if item.get("status") != "cancelled"]
    return {
        "timezone": TIMEZONE_NAME,
        "window_start": anchor.isoformat(),
        "window_end": window_end.isoformat(),
        "count": len(events),
        "events": events,
    }


def find_free_slots_impl(
    service: Any,
    date: str,
    duration_minutes: int = 30,
    workday_start: str = "09:00",
    workday_end: str = "18:00",
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Find free slots on ``date`` (YYYY-MM-DD) within Asia/Jerusalem working hours."""
    raw_date = (date or "").strip()
    try:
        target_date = dt_date.fromisoformat(raw_date)
    except ValueError as exc:
        raise ValueError(f"Invalid date '{date}'. Expected YYYY-MM-DD.") from exc

    if isinstance(duration_minutes, bool) or not isinstance(duration_minutes, int) or not 1 <= duration_minutes <= 1440:
        raise ValueError("duration_minutes must be an integer between 1 and 1440.")

    start_t, end_t = parse_hhmm(workday_start, "workday_start"), parse_hhmm(workday_end, "workday_end")
    work_start = datetime.combine(target_date, start_t, tzinfo=TZ)
    work_end = datetime.combine(target_date, end_t, tzinfo=TZ)
    if work_end <= work_start:
        raise ValueError("workday_end must be strictly after workday_start.")

    query_start = datetime.combine(target_date, time(0, 0), tzinfo=TZ)
    items = fetch_calendar_items(service, query_start, query_start + timedelta(days=1), f"find free slots on {raw_date}")
    busy = [iv for item in items if (iv := event_to_busy_interval(item, work_start, work_end)) is not None]
    merged_busy = merge_intervals(busy)
    min_delta = timedelta(minutes=duration_minutes)

    anchor = (now or datetime.now(TZ)).astimezone(TZ)
    cursor = work_start
    if target_date == anchor.date():
        cutoff = anchor.replace(second=0, microsecond=0)
        if anchor.second or anchor.microsecond:
            cutoff += timedelta(minutes=1)
        cursor = max(work_start, cutoff)

    free_slots: list[dict[str, Any]] = []
    for busy_start, busy_end in merged_busy:
        if busy_start - cursor >= min_delta:
            free_slots.append(_make_slot(cursor, busy_start))
        cursor = max(cursor, busy_end)
    if work_end - cursor >= min_delta:
        free_slots.append(_make_slot(cursor, work_end))

    return {
        "date": target_date.isoformat(),
        "timezone": TIMEZONE_NAME,
        "working_hours": f"{start_t.strftime('%H:%M')}-{end_t.strftime('%H:%M')}",
        "requested_duration_minutes": duration_minutes,
        "busy_blocks_count": len(merged_busy),
        "free_slots_count": len(free_slots),
        "free_slots": free_slots,
    }


def create_event_impl(
    service: Any,
    title: str,
    start: str,
    end: str,
    description: str = "",
) -> dict[str, Any]:
    """Create a calendar event on the primary calendar in Asia/Jerusalem time."""
    clean_title = (title or "").strip()
    if not clean_title:
        raise ValueError("title must be a non-empty string.")

    start_dt = parse_iso_datetime(start, "start")
    end_dt = parse_iso_datetime(end, "end")
    if end_dt <= start_dt:
        raise ValueError("end must be strictly after start.")

    event_body = {
        "summary": clean_title,
        "description": description or "",
        "start": {"dateTime": start_dt.isoformat(), "timeZone": TIMEZONE_NAME},
        "end": {"dateTime": end_dt.isoformat(), "timeZone": TIMEZONE_NAME},
    }
    try:
        created = service.events().insert(calendarId="primary", body=event_body).execute()
    except HttpError as exc:
        raise format_calendar_http_error(exc, "create calendar event") from exc

    return {
        "status": "event_created",
        "event_id": created.get("id", ""),
        "title": created.get("summary", clean_title),
        "start": (created.get("start") or {}).get("dateTime") or start_dt.isoformat(),
        "end": (created.get("end") or {}).get("dateTime") or end_dt.isoformat(),
        "timezone": TIMEZONE_NAME,
        "description": created.get("description", description or ""),
        "html_link": created.get("htmlLink", ""),
    }
