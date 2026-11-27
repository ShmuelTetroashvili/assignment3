# Prompt 07b — PR Triage Filtering, CC Validation, Calendar Pagination & MCP Prompt

## Context
Between the first live verification of `find_press_inquiries` (`Prompt 07`) and the next live triage run (`Prompt 08`), an additional refinement pass was executed in the CLI to harden edge cases discovered during review (committed in `9b29437`).

## Requirements Given to the Agent (Summary — Session Not Archived Verbatim)
- Sync English and Hebrew PR keywords in `find_press_inquiries`, exclude self-sent and draft messages (`-in:drafts -in:sent`), and use ASCII word-boundary matching so substrings like `"WordPress"` or `"Express"` do not trigger false matches.
- Add comma-separated email validation for `cc` in `create_draft`.
- Add `nextPageToken` pagination to Google Calendar queries in `calendar_utils.py`.
- Register a reusable `@mcp.prompt()` (`pr_inbox_triage`) and move PR triage tests into a dedicated `tests/test_pr_tools.py` module (keeping all files under 150 lines).

## Outcome (`9b29437`)
- Updated `src/pr_coordinator/` (`calendar_utils.py`, `gmail_parser.py`, `gmail_tools.py`, `pr_tools.py`, `server.py`) and expanded `tests/` to 5 modular files (`25 passed`).
