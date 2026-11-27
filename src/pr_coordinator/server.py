"""FastMCP stdio server for pr-coordinator.

Exposes 7 safe PR tools, 1 PR workflow prompt, and 1 read-only guidelines resource
across Gmail (read & draft only) and Google Calendar (Asia/Jerusalem). Never sends/deletes.
"""

from __future__ import annotations

import logging
import sys
from typing import Any

from mcp.server.fastmcp import FastMCP

from pr_coordinator.calendar_tools import create_event_impl, find_free_slots_impl, list_events_impl
from pr_coordinator.gmail_tools import create_draft_impl, read_email_impl, search_emails_impl
from pr_coordinator.google_client import get_calendar_service, get_gmail_service
from pr_coordinator.pr_tools import (
    PR_GUIDELINES_URI, build_pr_triage_prompt, find_press_inquiries_impl, get_pr_guidelines,
)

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
    """Search Gmail using Gmail query syntax; returns metadata summaries only.

    Read-only (never modifies or deletes). Args: query, max_results (1-25).
    """
    return search_emails_impl(get_gmail_service(), query=query, max_results=max_results)


@mcp.tool()
def read_email(message_id: str) -> dict[str, Any]:
    """Read full headers (including message_id_header), plain-text body, and attachments.

    Read-only (never modifies or deletes). Args: message_id from search/triage.
    """
    return read_email_impl(get_gmail_service(), message_id=message_id)


@mcp.tool()
def find_press_inquiries(days_back: int = 14, max_results: int = 10) -> dict[str, Any]:
    """Find and triage incoming English/Hebrew PR emails (campaigns, interviews, embargoes).

    Read-only; excludes drafts/sent/promotions/social and unclassified noise.
    Args: days_back (1-365), max_results (1-25).
    """
    return find_press_inquiries_impl(get_gmail_service(), days_back=days_back, max_results=max_results)


@mcp.tool()
def create_draft(
    to: str,
    subject: str,
    body: str,
    thread_id: str = "",
    cc: str = "",
    in_reply_to: str = "",
) -> dict[str, Any]:
    """Save a plain-text Gmail DRAFT only (never sends).

    Args: to, subject, body, optional thread_id, cc, and in_reply_to (RFC 2822 Message-ID).
    """
    return create_draft_impl(
        get_gmail_service(), to=to, subject=subject, body=body,
        thread_id=thread_id, cc=cc, in_reply_to=in_reply_to,
    )


@mcp.tool()
def list_events(days_ahead: int = 7) -> dict[str, Any]:
    """List upcoming primary Google Calendar events in Asia/Jerusalem time.

    Read-only (never edits or deletes). Args: days_ahead (1-365, default 7).
    """
    return list_events_impl(get_calendar_service(), days_ahead=days_ahead)


@mcp.tool()
def find_free_slots(
    date: str,
    duration_minutes: int = 30,
    workday_start: str = "09:00",
    workday_end: str = "18:00",
) -> dict[str, Any]:
    """Find continuous free slots on date (YYYY-MM-DD) in Asia/Jerusalem time.

    Read-only; excludes past slots when date is today. Args: date, duration_minutes, workday_start/end.
    """
    return find_free_slots_impl(
        get_calendar_service(), date=date, duration_minutes=duration_minutes,
        workday_start=workday_start, workday_end=workday_end,
    )


@mcp.tool()
def create_event(
    title: str,
    start: str,
    end: str,
    description: str = "",
) -> dict[str, Any]:
    """Create a new event on the primary Google Calendar in Asia/Jerusalem time.

    Create-only (never deletes). Args: title, ISO 8601 start/end (naive = Asia/Jerusalem).
    """
    return create_event_impl(
        get_calendar_service(), title=title, start=start, end=end, description=description,
    )


@mcp.resource(PR_GUIDELINES_URI, mime_type="text/markdown")
def pr_guidelines() -> str:
    """Read-only PR/media response, embargo, scheduling, and safety guidelines."""
    return get_pr_guidelines()


@mcp.prompt()
def pr_inbox_triage(days_back: int = 14) -> str:
    """Reusable PR workflow prompt: triage inquiries, check slots, draft replies safely."""
    return build_pr_triage_prompt(days_back=days_back)


def main() -> None:
    """Run the pr-coordinator MCP server over stdio transport."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
