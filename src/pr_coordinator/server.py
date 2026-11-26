"""FastMCP stdio server for pr-coordinator.

Exposes six safe PR coordination tools across Gmail (read & draft only) and
Google Calendar (Asia/Jerusalem time zone). No tool sends emails or deletes
emails or events.
"""

from __future__ import annotations

import logging
import sys
from typing import Any

from mcp.server.fastmcp import FastMCP

from pr_coordinator.calendar_tools import (
    create_event_impl,
    find_free_slots_impl,
    list_events_impl,
)
from pr_coordinator.gmail_tools import (
    create_draft_impl,
    read_email_impl,
    search_emails_impl,
)
from pr_coordinator.google_client import get_calendar_service, get_gmail_service

# Never write logs to stdout because MCP stdio transport owns stdout.
logging.basicConfig(
    level=logging.WARNING,
    stream=sys.stderr,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

mcp = FastMCP(
    "pr-coordinator",
    instructions=(
        "PR Coordinator MCP server for Gmail (read and draft only) and Google Calendar "
        "in the Asia/Jerusalem time zone. Never sends emails and never deletes emails or events."
    ),
)


@mcp.tool()
def search_emails(query: str, max_results: int = 10) -> dict[str, Any]:
    """Search Gmail messages matching a Gmail query string and return metadata summaries.

    Args:
        query: Gmail search query (e.g., 'from:press@example.com', 'subject:embargo', 'newer_than:7d').
        max_results: Maximum number of matching messages to return (1 to 100, default 10).

    Returns:
        A dictionary containing the query, result count, and matching email summaries
        (message_id, thread_id, subject, from, to, date, snippet). Read-only.
    """
    service = get_gmail_service()
    return search_emails_impl(service, query=query, max_results=max_results)


@mcp.tool()
def read_email(message_id: str) -> dict[str, Any]:
    """Read the full headers, body text, and attachment metadata of a specific Gmail message.

    Args:
        message_id: The Gmail message ID (for example, returned by search_emails).

    Returns:
        A dictionary with message headers (subject, from, to, cc, date), labels,
        snippet, decoded plain-text body, and attachment metadata. Read-only.
    """
    service = get_gmail_service()
    return read_email_impl(service, message_id=message_id)


@mcp.tool()
def create_draft(to: str, subject: str, body: str) -> dict[str, Any]:
    """Create a Gmail DRAFT email only without sending it.

    The draft is saved to the user's Gmail Drafts folder for manual review.
    This tool never sends emails.

    Args:
        to: Recipient email address (e.g., 'journalist@outlet.com').
        subject: Subject line for the draft email.
        body: Plain-text body content of the draft email.

    Returns:
        A dictionary confirming the draft creation with draft_id, message_id,
        and sent=False.
    """
    service = get_gmail_service()
    return create_draft_impl(service, to=to, subject=subject, body=body)


@mcp.tool()
def list_events(days_ahead: int = 7) -> dict[str, Any]:
    """List upcoming Google Calendar events from the primary calendar in Asia/Jerusalem time.

    Args:
        days_ahead: Number of days from now to look ahead (1 to 365, default 7).

    Returns:
        A dictionary with the Asia/Jerusalem time window and a list of upcoming events
        (event_id, title, start, end, description, location, status, html_link, attendees).
    """
    service = get_calendar_service()
    return list_events_impl(service, days_ahead=days_ahead)


@mcp.tool()
def find_free_slots(date: str, duration_minutes: int = 30) -> dict[str, Any]:
    """Find available free time slots on a specific date in the Asia/Jerusalem time zone.

    Checks the primary Google Calendar during working hours (09:00-18:00 Asia/Jerusalem)
    and returns all continuous free intervals that are at least duration_minutes long.

    Args:
        date: Target date in YYYY-MM-DD format (e.g., '2026-11-27').
        duration_minutes: Minimum required slot length in minutes (1 to 540, default 30).

    Returns:
        A dictionary listing available free slots with ISO timestamps, local HH:MM times,
        and slot duration in minutes.
    """
    service = get_calendar_service()
    return find_free_slots_impl(service, date=date, duration_minutes=duration_minutes)


@mcp.tool()
def create_event(
    title: str,
    start: str,
    end: str,
    description: str = "",
) -> dict[str, Any]:
    """Create a new event on the primary Google Calendar in the Asia/Jerusalem time zone.

    Args:
        title: Event title/summary.
        start: Start date and time in ISO 8601 format (e.g., '2026-11-27T10:00:00' or
            '2026-11-27T10:00:00+02:00'). Naive timestamps are treated as Asia/Jerusalem.
        end: End date and time in ISO 8601 format, strictly after start.
        description: Optional event description or agenda notes.

    Returns:
        A dictionary confirming the created event with event_id, title, start, end,
        timezone, description, and html_link.
    """
    service = get_calendar_service()
    return create_event_impl(
        service,
        title=title,
        start=start,
        end=end,
        description=description,
    )


def main() -> None:
    """Run the pr-coordinator MCP server over stdio transport."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
