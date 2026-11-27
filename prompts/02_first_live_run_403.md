# Prompt 02 — First Live End-to-End Test (Surfaced HTTP 403)

## Context
After registering `pr-coordinator` in `.agents/mcp_config.json`, I tested the real PR coordination workflow in natural language without naming individual tools.

## Prompt
```text
Check my latest email about a campaign collaboration, see if I am free at the requested time in my calendar, book the meeting if I'm free, and prepare a polite draft reply
```

## What Happened
- `list_events` worked against Google Calendar.
- `search_emails` failed with **HTTP 403 Permission Denied** because the existing `C:\uoh\clients\token.json` from L05 did not include the required Gmail scopes (`gmail.readonly` and `gmail.compose`).
- The server did **not** open a browser (as designed) and returned a clear error naming the missing scopes, which directed the next troubleshooting prompt.
