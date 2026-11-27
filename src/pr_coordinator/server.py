"""FastMCP stdio server for pr-coordinator.

Exposes 7 safe PR coordination tools across Gmail (read & draft only) and
Google Calendar (Asia/Jerusalem time zone). No tool sends emails or deletes
emails or calendar events.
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
from pr_coordinator.pr_tools import find_press_inquiries_impl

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
        "in Asia/Jerusalem time. Never sends emails and never deletes emails or events."
    ),
)


@mcp.tool()
def search_emails(query: str, max_results: int = 10) -> dict[str, Any]:
    """Search Gmail messages using Gmail query syntax and return metadata summaries.

    Read-only. Args: query (e.g., 'from:press@example.com'), max_results (1-25).
    """
    return search_emails_impl(get_gmail_service(), query=query, max_results=max_results)


@mcp.tool()
def read_email(message_id: str) -> dict[str, Any]:
    """Read full headers, plain-text body, and attachments of one Gmail message.

    Read-only. Args: message_id (returned by search_emails or find_press_inquiries).
    """
    return read_email_impl(get_gmail_service(), message_id=message_id)


@mcp.tool()
def find_press_inquiries(days_back: int = 14, max_results: int = 10) -> dict[str, Any]:
    """Find and triage recent PR/media emails (campaigns, interviews, embargoes).

    Read-only PR tool. Searches recent English/Hebrew PR inquiries, labels each by
    category and urgency, and prioritizes urgent or embargoed items first.
    """
    return find_press_inquiries_impl(
        get_gmail_service(), days_back=days_back, max_results=max_results
    )


@mcp.tool()
def create_draft(
    to: str,
    subject: str,
    body: str,
    thread_id: str = "",
) -> dict[str, Any]:
    """Create a Gmail DRAFT email only (never sends).

    Saves the draft to Gmail Drafts for manual human review. Pass optional thread_id
    to attach the draft as a threaded reply to an existing conversation.
    """
    return create_draft_impl(
        get_gmail_service(), to=to, subject=subject, body=body, thread_id=thread_id
    )


@mcp.tool()
def list_events(days_ahead: int = 7) -> dict[str, Any]:
    """List upcoming Google Calendar events in Asia/Jerusalem time.

    Read-only. Args: days_ahead (1-365, default 7).
    """
    return list_events_impl(get_calendar_service(), days_ahead=days_ahead)


@mcp.tool()
def find_free_slots(
    date: str,
    duration_minutes: int = 30,
    workday_start: str = "09:00",
    workday_end: str = "18:00",
) -> dict[str, Any]:
    """Find free slots on date (YYYY-MM-DD) in Asia/Jerusalem time.

    Read-only. Checks working hours (default 09:00-18:00) and returns continuous free
    intervals of at least duration_minutes.
    """
    return find_free_slots_impl(
        get_calendar_service(),
        date=date,
        duration_minutes=duration_minutes,
        workday_start=workday_start,
        workday_end=workday_end,
    )


@mcp.tool()
def create_event(
    title: str,
    start: str,
    end: str,
    description: str = "",
) -> dict[str, Any]:
    """Create a new event on the primary Google Calendar in Asia/Jerusalem time.

    Creates only (never deletes). start/end must be ISO 8601 (naive = Asia/Jerusalem).
    """
    return create_event_impl(
        get_calendar_service(), title=title, start=start, end=end, description=description
    )


def main() -> None:
    """Run the pr-coordinator MCP server over stdio transport."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
