"""Google Calendar operations for pr-coordinator in the Asia/Jerusalem time zone.

This module intentionally does NOT implement event deletion.
"""

from __future__ import annotations

from datetime import date as dt_date
from datetime import datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from googleapiclient.errors import HttpError

TIMEZONE_NAME = "Asia/Jerusalem"
TZ = ZoneInfo(TIMEZONE_NAME)
WORKDAY_START = time(9, 0)
WORKDAY_END = time(18, 0)


def _format_http_error(exc: HttpError, action: str) -> RuntimeError:
    """Convert a Google Calendar API HttpError into a clear, secret-free RuntimeError."""
    status = getattr(exc.resp, "status", None)
    if status == 403:
        return RuntimeError(
            f"Google Calendar permission denied (HTTP 403) while attempting to {action}. "
            "Ensure token.json in GOOGLE_PRIVATE_DIR includes the calendar.events scope."
        )
    if status == 404:
        return RuntimeError(
            f"Google Calendar resource not found (HTTP 404) while attempting to {action}."
        )
    return RuntimeError(
        f"Google Calendar API error (HTTP {status or 'unknown'}) while attempting to {action}."
    )


def parse_iso_datetime(value: str, field_name: str) -> datetime:
    """Parse an ISO 8601 datetime string into an Asia/Jerusalem timezone-aware datetime."""
    raw = (value or "").strip()
    if not raw:
        raise ValueError(f"{field_name} must be a non-empty ISO 8601 datetime string.")

    # Reject date-only values where a full timestamp is required.
    if "T" not in raw and " " not in raw:
        raise ValueError(
            f"{field_name} must include both date and time in ISO 8601 format "
            "(for example, '2026-11-27T10:00:00' or '2026-11-27T10:00:00+02:00')."
        )

    normalized = raw[:-1] + "+00:00" if raw.endswith(("Z", "z")) else raw
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValueError(
            f"Invalid ISO 8601 datetime for {field_name}: '{value}'. "
            "Expected format such as '2026-11-27T10:00:00' or '2026-11-27T10:00:00+02:00'."
        ) from exc

    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=TZ)
    return parsed.astimezone(TZ)


def _format_event(event: dict[str, Any]) -> dict[str, Any]:
    """Serialize a Google Calendar event into a concise dictionary."""
    start_obj = event.get("start") or {}
    end_obj = event.get("end") or {}
    attendees = [
        {
            "email": a.get("email", ""),
            "response_status": a.get("responseStatus", ""),
        }
        for a in (event.get("attendees") or [])
        if isinstance(a, dict) and a.get("email")
    ]
    return {
        "event_id": event.get("id", ""),
        "title": event.get("summary", "(No Title)"),
        "start": start_obj.get("dateTime") or start_obj.get("date") or "",
        "end": end_obj.get("dateTime") or end_obj.get("date") or "",
        "description": event.get("description", ""),
        "location": event.get("location", ""),
        "status": event.get("status", ""),
        "html_link": event.get("htmlLink", ""),
        "attendees": attendees,
    }


def list_events_impl(
    service: Any,
    days_ahead: int = 7,
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    """List upcoming events on the primary calendar for the next ``days_ahead`` days."""
    if not isinstance(days_ahead, int) or days_ahead < 1 or days_ahead > 365:
        raise ValueError("days_ahead must be an integer between 1 and 365.")

    anchor = (now or datetime.now(TZ)).astimezone(TZ)
    window_end = anchor + timedelta(days=days_ahead)

    try:
        response = (
            service.events()
            .list(
                calendarId="primary",
                timeMin=anchor.isoformat(),
                timeMax=window_end.isoformat(),
                singleEvents=True,
                orderBy="startTime",
                timeZone=TIMEZONE_NAME,
            )
            .execute()
        )
    except HttpError as exc:
        raise _format_http_error(exc, "list calendar events") from exc

    items = response.get("items") or []
    events = [_format_event(item) for item in items if item.get("status") != "cancelled"]

    return {
        "timezone": TIMEZONE_NAME,
        "window_start": anchor.isoformat(),
        "window_end": window_end.isoformat(),
        "count": len(events),
        "events": events,
    }


def _event_to_busy_interval(
    event: dict[str, Any],
    window_start: datetime,
    window_end: datetime,
) -> tuple[datetime, datetime] | None:
    """Convert a Google Calendar event to a clamped busy interval within the workday."""
    if event.get("status") == "cancelled":
        return None
    if event.get("transparency") == "transparent":
        # Marked as "Free" in Google Calendar.
        return None

    start_obj = event.get("start") or {}
    end_obj = event.get("end") or {}

    if "dateTime" in start_obj and "dateTime" in end_obj:
        ev_start = parse_iso_datetime(start_obj["dateTime"], "event start")
        ev_end = parse_iso_datetime(end_obj["dateTime"], "event end")
    elif "date" in start_obj and "date" in end_obj:
        start_day = dt_date.fromisoformat(start_obj["date"])
        end_day = dt_date.fromisoformat(end_obj["date"])
        ev_start = datetime.combine(start_day, time(0, 0), tzinfo=TZ)
        ev_end = datetime.combine(end_day, time(0, 0), tzinfo=TZ)
    else:
        return None

    clamped_start = max(ev_start, window_start)
    clamped_end = min(ev_end, window_end)
    if clamped_end <= clamped_start:
        return None
    return clamped_start, clamped_end


def _merge_intervals(
    intervals: list[tuple[datetime, datetime]],
) -> list[tuple[datetime, datetime]]:
    """Merge overlapping or contiguous datetime intervals."""
    if not intervals:
        return []
    ordered = sorted(intervals, key=lambda pair: (pair[0], pair[1]))
    merged: list[tuple[datetime, datetime]] = [ordered[0]]
    for current_start, current_end in ordered[1:]:
        prev_start, prev_end = merged[-1]
        if current_start <= prev_end:
            merged[-1] = (prev_start, max(prev_end, current_end))
        else:
            merged.append((current_start, current_end))
    return merged


def find_free_slots_impl(
    service: Any,
    date: str,
    duration_minutes: int = 30,
) -> dict[str, Any]:
    """Find free slots on ``date`` (YYYY-MM-DD) between 09:00 and 18:00 Asia/Jerusalem."""
    raw_date = (date or "").strip()
    try:
        target_date = dt_date.fromisoformat(raw_date)
    except ValueError as exc:
        raise ValueError(
            f"Invalid date '{date}'. Expected ISO format YYYY-MM-DD (for example, '2026-11-27')."
        ) from exc

    if not isinstance(duration_minutes, int) or duration_minutes < 1 or duration_minutes > 540:
        raise ValueError("duration_minutes must be an integer between 1 and 540.")

    work_start = datetime.combine(target_date, WORKDAY_START, tzinfo=TZ)
    work_end = datetime.combine(target_date, WORKDAY_END, tzinfo=TZ)
    # Query the full calendar day so all-day events and events overlapping 09:00/18:00 are included.
    query_start = datetime.combine(target_date, time(0, 0), tzinfo=TZ)
    query_end = query_start + timedelta(days=1)

    try:
        response = (
            service.events()
            .list(
                calendarId="primary",
                timeMin=query_start.isoformat(),
                timeMax=query_end.isoformat(),
                singleEvents=True,
                orderBy="startTime",
                timeZone=TIMEZONE_NAME,
            )
            .execute()
        )
    except HttpError as exc:
        raise _format_http_error(exc, f"find free slots on {raw_date}") from exc

    busy_intervals: list[tuple[datetime, datetime]] = []
    for item in response.get("items") or []:
        interval = _event_to_busy_interval(item, work_start, work_end)
        if interval is not None:
            busy_intervals.append(interval)

    merged_busy = _merge_intervals(busy_intervals)
    min_delta = timedelta(minutes=duration_minutes)

    free_slots: list[dict[str, Any]] = []
    cursor = work_start
    for busy_start, busy_end in merged_busy:
        if busy_start - cursor >= min_delta:
            free_slots.append(
                {
                    "start": cursor.isoformat(),
                    "end": busy_start.isoformat(),
                    "start_local": cursor.strftime("%H:%M"),
                    "end_local": busy_start.strftime("%H:%M"),
                    "duration_minutes": int((busy_start - cursor).total_seconds() // 60),
                }
            )
        cursor = max(cursor, busy_end)

    if work_end - cursor >= min_delta:
        free_slots.append(
            {
                "start": cursor.isoformat(),
                "end": work_end.isoformat(),
                "start_local": cursor.strftime("%H:%M"),
                "end_local": work_end.strftime("%H:%M"),
                "duration_minutes": int((work_end - cursor).total_seconds() // 60),
            }
        )

    return {
        "date": target_date.isoformat(),
        "timezone": TIMEZONE_NAME,
        "working_hours": f"{WORKDAY_START.strftime('%H:%M')}-{WORKDAY_END.strftime('%H:%M')}",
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
        "start": {
            "dateTime": start_dt.isoformat(),
            "timeZone": TIMEZONE_NAME,
        },
        "end": {
            "dateTime": end_dt.isoformat(),
            "timeZone": TIMEZONE_NAME,
        },
    }

    try:
        created = (
            service.events()
            .insert(calendarId="primary", body=event_body)
            .execute()
        )
    except HttpError as exc:
        raise _format_http_error(exc, "create calendar event") from exc

    created_start = (created.get("start") or {}).get("dateTime") or start_dt.isoformat()
    created_end = (created.get("end") or {}).get("dateTime") or end_dt.isoformat()

    return {
        "status": "event_created",
        "event_id": created.get("id", ""),
        "title": created.get("summary", clean_title),
        "start": created_start,
        "end": created_end,
        "timezone": TIMEZONE_NAME,
        "description": created.get("description", description or ""),
        "html_link": created.get("htmlLink", ""),
    }
