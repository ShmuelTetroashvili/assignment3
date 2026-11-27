"""Date, time, interval, and formatting helpers for Google Calendar tools."""

from __future__ import annotations

from datetime import date as dt_date
from datetime import datetime, time
from typing import Any
from zoneinfo import ZoneInfo

from googleapiclient.errors import HttpError

TIMEZONE_NAME = "Asia/Jerusalem"
TZ = ZoneInfo(TIMEZONE_NAME)


def format_calendar_http_error(exc: HttpError, action: str) -> RuntimeError:
    """Convert a Google Calendar HttpError into a clear, secret-free RuntimeError."""
    status = getattr(exc.resp, "status", None)
    if status == 403:
        return RuntimeError(
            f"Google Calendar permission denied (HTTP 403) while attempting to {action}. "
            "Ensure token.json in GOOGLE_PRIVATE_DIR includes the calendar scope."
        )
    if status == 404:
        return RuntimeError(
            f"Google Calendar resource not found (HTTP 404) while attempting to {action}."
        )
    return RuntimeError(
        f"Google Calendar API error (HTTP {status or 'unknown'}) while attempting to {action}."
    )


def parse_iso_datetime(value: str, field_name: str) -> datetime:
    """Parse an ISO 8601 datetime string into an Asia/Jerusalem aware datetime."""
    raw = (value or "").strip()
    if not raw or ("T" not in raw and " " not in raw):
        raise ValueError(f"{field_name} must be an ISO 8601 datetime (e.g., '2026-12-01T11:00:00').")
    normalized = raw[:-1] + "+00:00" if raw.endswith(("Z", "z")) else raw
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValueError(f"Invalid ISO 8601 datetime for {field_name}: '{value}'.") from exc
    return parsed.replace(tzinfo=TZ) if parsed.tzinfo is None else parsed.astimezone(TZ)


def parse_hhmm(value: str, field_name: str) -> time:
    """Parse a 24-hour 'HH:MM' time string."""
    parts = (value or "").strip().split(":")
    try:
        if len(parts) != 2:
            raise ValueError
        return time(int(parts[0]), int(parts[1]))
    except ValueError as exc:
        raise ValueError(f"Invalid {field_name} '{value}'. Expected HH:MM (e.g., '09:00').") from exc


def fetch_calendar_items(
    service: Any,
    time_min: datetime,
    time_max: datetime,
    action: str,
    max_pages: int = 10,
) -> list[dict[str, Any]]:
    """Fetch expanded single events across pages from the primary calendar."""
    items: list[dict[str, Any]] = []
    page_token: str | None = None
    for _ in range(max_pages):
        params: dict[str, Any] = {
            "calendarId": "primary",
            "timeMin": time_min.isoformat(),
            "timeMax": time_max.isoformat(),
            "singleEvents": True,
            "orderBy": "startTime",
            "timeZone": TIMEZONE_NAME,
        }
        if page_token:
            params["pageToken"] = page_token
        try:
            response = service.events().list(**params).execute()
        except HttpError as exc:
            raise format_calendar_http_error(exc, action) from exc
        items.extend(response.get("items") or [])
        page_token = response.get("nextPageToken")
        if not page_token:
            break
    return items


def format_event(event: dict[str, Any]) -> dict[str, Any]:
    """Serialize a Google Calendar event into a concise dictionary."""
    start_obj, end_obj = event.get("start") or {}, event.get("end") or {}
    attendees = [
        {"email": a.get("email", ""), "response_status": a.get("responseStatus", "")}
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


def event_to_busy_interval(
    event: dict[str, Any],
    window_start: datetime,
    window_end: datetime,
) -> tuple[datetime, datetime] | None:
    """Convert a Google Calendar event to a clamped busy interval within the window."""
    if event.get("status") == "cancelled" or event.get("transparency") == "transparent":
        return None
    start_obj, end_obj = event.get("start") or {}, event.get("end") or {}
    if "dateTime" in start_obj and "dateTime" in end_obj:
        ev_start = parse_iso_datetime(start_obj["dateTime"], "event start")
        ev_end = parse_iso_datetime(end_obj["dateTime"], "event end")
    elif "date" in start_obj and "date" in end_obj:
        ev_start = datetime.combine(dt_date.fromisoformat(start_obj["date"]), time(0, 0), tzinfo=TZ)
        ev_end = datetime.combine(dt_date.fromisoformat(end_obj["date"]), time(0, 0), tzinfo=TZ)
    else:
        return None
    clamped_start, clamped_end = max(ev_start, window_start), min(ev_end, window_end)
    return (clamped_start, clamped_end) if clamped_end > clamped_start else None


def merge_intervals(intervals: list[tuple[datetime, datetime]]) -> list[tuple[datetime, datetime]]:
    """Merge overlapping or contiguous datetime intervals."""
    if not intervals:
        return []
    ordered = sorted(intervals, key=lambda pair: (pair[0], pair[1]))
    merged = [ordered[0]]
    for current_start, current_end in ordered[1:]:
        prev_start, prev_end = merged[-1]
        if current_start <= prev_end:
            merged[-1] = (prev_start, max(prev_end, current_end))
        else:
            merged.append((current_start, current_end))
    return merged
