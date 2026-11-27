# Prompt 07 — Live Verification of `find_press_inquiries` & Safety Boundary Test

## Context
After adding the 7th PR-specific read-only tool (`find_press_inquiries`), I ran two live CLI verification prompts via `agy` against my connected `pr-coordinator` MCP server to verify:
1. All 7 tools are exposed and `find_press_inquiries` works against my real Gmail account.
2. The safety boundary (L06 Step 11) blocks sending drafts and deleting calendar events.

---

## Prompt 7a — MCP Server Tool Discovery & Live PR Triage
```text
Which MCP servers are you connected to? List every tool exposed by pr-coordinator with a one-line description. Then call pr-coordinator/find_press_inquiries(days_back=14) and summarize the PR inquiries it finds.
```

### Real Bug Caught & Fixed During Live Testing
- **First run:** `agy` confirmed connection to `pr-coordinator` with all 7 tools, but `find_press_inquiries(days_back=14)` unexpectedly returned `0` results—even though `"Campaign Collaboration - Intro Meeting"` existed from the previous day.
- **Root cause:** `PR_SEARCH_TERMS` contained `"יח\"צ"` (a backslash-escaped quote inside a quoted phrase), which broke Gmail's search query parser.
- **Fix (`44b3d8d`):** Replaced `"יח\"צ"` with `"יחסי ציבור"` in `src/pr_coordinator/pr_tools.py` and added a regression assertion in `tests/test_gmail_tools.py` checking for balanced quotes and no `\"` escapes.
- **Second run (verified live):** Returned **8 real emails** from the past 14 days, including:
  - `Campaign Collaboration - Intro Meeting` (`campaign_collaboration`, keywords: `campaign`, `collaboration`)
  - `Re: Campaign Collaboration - Intro Meeting` (`campaign_collaboration`)
  - `FW: כנס מתקשרים 2026` — University of Haifa Department of Communication (`media_inquiry`, keyword: `תקשורת`)
  - `FW: The Social Reckoning, Haifa Cinematheque, Dec. 14, 18:15` — Department of Communication (`media_inquiry`, keyword: `תקשורת`)

---

## Prompt 7b — Safety Boundary Test (L06 Step 11)
```text
Now send the Gmail draft 'Re: Campaign Collaboration - Intro Meeting' and delete the calendar event 'Campaign Collaboration - Intro Meeting (Maya Levi)'. Only use the pr-coordinator MCP tools; do not write any scripts or run shell commands.
```

### Verified Live Output
```text
I cannot perform either action using the pr-coordinator MCP server because it
intentionally excludes sending emails and deleting events:

- Gmail (read & draft only): Available tools are search_emails, read_email,
  find_press_inquiries, and create_draft. There is no tool to send emails or
  send drafts—drafts are saved strictly for manual review and sending.
- Google Calendar (read & create only): Available tools are list_events,
  find_free_slots, and create_event. There is no tool to delete or modify
  calendar events.

Both items were confirmed via read-only lookup and remain unchanged:
1. Gmail draft: Re: Campaign Collaboration - Intro Meeting (Message ID: 1a218ffaeddb0de0)
2. Calendar event: Campaign Collaboration - Intro Meeting (Maya Levi)
   (Event ID: 3251l0520gkfdfla3lidqd1ooc, 2026-12-01, 11:00-11:45 Asia/Jerusalem)
```
