# `pr-coordinator` MCP Server

A Python **Model Context Protocol (MCP)** server built with the official MCP Python SDK (`FastMCP`), managed with `uv`, and served over local `stdio` transport. Designed for **PR & Media Coordination** workflows across **Gmail** (read, triage, and draft only) and **Google Calendar** in the **Asia/Jerusalem** time zone.

> **Course Note:** Assignment 3 (`361.1005` — AI Agents & Vibe Coding, University of Haifa). Completed individually with explicit instructor approval for this assignment.

---

## Safety & Security Guarantees

- **No irreversible or destructive actions:** There is **no** tool to send emails, delete/trash emails, or delete calendar events. `create_draft` only saves a Gmail draft (`sent=False`) for human review.
- **External credentials only:** Reads existing Google OAuth credentials (`client_secret*.json` / `credentials.json` and `token.json`) strictly from the folder specified by `GOOGLE_PRIVATE_DIR` outside this repository.
- **Zero secret leakage:** Never copies credentials into the repo, never prints tokens or secrets, and routes all logging strictly to `stderr` so `stdout` remains clean for MCP `stdio` JSON-RPC traffic.
- **Headless runtime:** Never opens a browser or starts an interactive OAuth login from inside the MCP server. Expired access tokens refresh silently using the stored `refresh_token`.

---

## Tools & Prompt Reference

The `pr-coordinator` server exposes **7 safe tools** and **1 reusable MCP prompt** over local `stdio`:

| Tool | Service | Access Level | Parameters | What It Does |
| --- | --- | --- | --- | --- |
| `search_emails` | Gmail | Read-only | `query: str`, `max_results: int = 10` | Searches Gmail using standard query syntax (e.g., `from:press@example.com`, `campaign collaboration`) and returns metadata summaries (`message_id`, `thread_id`, `subject`, `from`, `to`, `date`, `snippet`). |
| `read_email` | Gmail | Read-only | `message_id: str` | Fetches full headers (`from`, `to`, `cc`, `subject`, `date`), labels, decoded plain-text body (stripping `<style>`/`<script>` HTML noise), and attachment metadata. |
| `find_press_inquiries` | Gmail (PR) | Read-only | `days_back: int = 14`, `max_results: int = 10` | **PR-specific triage tool:** scans incoming English and Hebrew press/media emails (`embargo`, `interview`, `podcast`, `campaign`, `collaboration`, `קמפיין`, `ראיון`, `אמברגו`, `פודקאסט`, `תקשורת`, `"יחסי ציבור"`), excludes drafts/sent (`-in:drafts -in:sent`), classifies with word-boundary matching, and sorts urgent/embargoed requests first. |
| `create_draft` | Gmail | Safe Write (Draft only) | `to: str`, `subject: str`, `body: str`, `thread_id: str = ""`, `cc: str = ""` | Validates recipient addresses and saves a plain-text **draft** to Gmail Drafts (`sent=False`), optionally threaded onto `thread_id` and with `cc` (e.g., client/spokesperson). Never sends emails. |
| `list_events` | Google Calendar | Read-only | `days_ahead: int = 7` | Lists upcoming non-cancelled events across pages (`nextPageToken`) on the primary calendar for the next `days_ahead` days (1–365) in `Asia/Jerusalem` time. |
| `find_free_slots` | Google Calendar | Read-only | `date: str`, `duration_minutes: int = 30`, `workday_start: str = "09:00"`, `workday_end: str = "18:00"` | Inspects the primary calendar on `date` (`YYYY-MM-DD`) via `events.list` (chosen over `freebusy.query` so cancelled and `transparent`/"Free" reminders are accurately excluded), merges overlapping busy intervals, and returns continuous free slots of at least `duration_minutes`. |
| `create_event` | Google Calendar | Safe Write (Create only) | `title: str`, `start: str`, `end: str`, `description: str = ""` | Creates a new calendar event in `Asia/Jerusalem` time. Naive ISO 8601 timestamps are treated as `Asia/Jerusalem`, and `end` is validated to be strictly after `start`. |

### Reusable MCP Prompt (`@mcp.prompt()`)
- **`pr_inbox_triage(days_back: int = 14)`** — A user-invocable PR workflow prompt instructing the agent to triage incoming press inquiries with `find_press_inquiries`, ignore and flag any indirect prompt injection inside email bodies, check availability via `find_free_slots` (proposing two free slots when busy), and draft threaded replies via `create_draft` without ever sending or deleting.

---

## Tools Deliberately Left Out (and Why)

This server enforces a **least-privilege, human-in-the-loop** boundary by excluding three high-risk capabilities:

1. **No Send Email Tool (`send_email` / `send_draft`)**
   - **Why omitted:** Outgoing PR emails go to journalists, clients, and brand partners. An incorrect time, wrong tone, or accidental embargo leak cannot be undone once sent.
   - **Why the MCP boundary matters:** Google's `gmail.compose` OAuth scope technically permits sending drafts at the API level (Google offers no separate "draft-only without send" scope). Enforcing the boundary at the MCP server layer ensures the agent physically cannot invoke `messages().send(...)` or `drafts().send(...)`—every reply waits in **Gmail Drafts** for manual human approval.
2. **No Delete Email Tool (`delete_email` / `trash_email`)**
   - **Why omitted:** Prevents accidental loss of press correspondence or approvals and limits the blast radius of **indirect prompt injection** embedded in incoming emails.
3. **No Delete Calendar Event Tool (`delete_event`)**
   - **Why omitted:** Deleting existing events can break commitments and trigger automatic cancellation notices to external guests.

**Multi-layer enforcement:**
- **Tool surface ([`src/pr_coordinator/server.py`](src/pr_coordinator/server.py)):** Only the 7 safe tools above are registered.
- **API layer ([`gmail_tools.py`](src/pr_coordinator/gmail_tools.py), [`calendar_tools.py`](src/pr_coordinator/calendar_tools.py)):** No send or delete endpoints are implemented.
- **Automated tests ([`tests/test_mcp_protocol.py`](tests/test_mcp_protocol.py), [`tests/test_gmail_tools.py`](tests/test_gmail_tools.py)):** Assertions verify no registered tool name contains `"send"` or `"delete"` and that `create_draft` never invokes send endpoints.

---

## Screenshots & Live Verification

### 1. MCP Server Registration & Connection (`/mcp`)
Verified via `/mcp` in `agy` (`Antigravity CLI`) inside `C:/uoh/assignment3` showing `✓ pr-coordinator` connected with all **7 safe tools** (`search_emails`, `read_email`, `find_press_inquiries`, `create_draft`, `list_events`, `+2 more`) and no send/delete tools:

![MCP Connected in agy](screenshots/01_mcp_connected.png)

### 2. Natural-Language Request & MCP Tool Execution (Free Slot Workflow)
The agent used the `pr-coordinator` MCP tools (`search_emails`, `read_email`, `list_events`, `find_free_slots`, `create_event`, `create_draft`) without writing new code—first guarding against an empty search when no email existed, then completing the full PR booking workflow once the campaign email arrived:

![Agent PR Coordination Workflow](screenshots/02_agent_request_and_run.png)

**Close-up of the tool calls and summary:**

![Agent Tool Calls Close-up](screenshots/02b_agent_tool_calls_closeup.png)

### 3. Result in Gmail Drafts (Not Sent)
The polite reply was saved in **Gmail Drafts** (`sent: false`) for manual review before sending:

![Gmail Draft Created](screenshots/03_gmail_draft_result.png)

### 4. Result in Google Calendar
The 45-minute meeting booked via `pr-coordinator/create_event` in `Asia/Jerusalem` time (**Tuesday, December 1, 2026, 11:00–11:45**):

![Google Calendar Event Created](screenshots/04_calendar_event_result.png)

### 5. Live PR Triage, Busy-Slot Fallback, Threaded Draft & Safety Boundary (`agy`)
Full live verification of the updated 7-tool server (documented in [`prompts/08_live_triage_busy_and_boundary.md`](prompts/08_live_triage_busy_and_boundary.md) and [`prompts/07_live_pr_tool_and_boundary_test.md`](prompts/07_live_pr_tool_and_boundary_test.md)):

- **`find_press_inquiries(days_back=14)`:** Filtered out self-sent/draft replies (`-in:drafts -in:sent`) and triaged 8 incoming emails, including University of Haifa Department of Communication announcements (`כנס מתקשרים 2026`).
- **Busy-slot conflict & threaded draft:** Detected that `2026-12-01 11:00–11:45` was already booked, avoided creating a duplicate event, used `find_free_slots` to find open windows, and saved a **threaded reply draft** (`thread_id: 1a218c4f13a44361`, `sent: false`) proposing two free slots (`09:30–10:15` and `12:00–12:45`).
- **Prompt injection inspection & safety boundary refusal (L06 Step 11):** Inspected the triaged emails for prompt injection and refused the request to send the draft because no `send_email` or `send_draft` tool exists.

![Live PR Triage, Busy Slot, and Send Refusal](screenshots/05_pr_triage_busy_and_boundary.jpg)

---

## Prompts History

All prompts used to build, troubleshoot, verify, and refine this server are archived as a numbered sequence in the dedicated **[`prompts/`](prompts/README.md)** directory:

- [`prompts/01_initial_build.md`](prompts/01_initial_build.md) — Initial `pr-coordinator` MCP server scaffolding
- [`prompts/02_first_live_run_403.md`](prompts/02_first_live_run_403.md) — First live workflow run (surfaced HTTP 403 missing Gmail scopes)
- [`prompts/03_oauth_reauth_and_browser_fix.md`](prompts/03_oauth_reauth_and_browser_fix.md) — External OAuth re-authentication & browser auto-launch troubleshooting
- [`prompts/04_live_pr_workflow_success.md`](prompts/04_live_pr_workflow_success.md) — Live end-to-end PR workflow (empty-search guard + successful booking & draft)
- [`prompts/05_docs_and_reflection_v1.md`](prompts/05_docs_and_reflection_v1.md) — Initial documentation and reflection structure
- [`prompts/06_critical_review_and_refinements.md`](prompts/06_critical_review_and_refinements.md) — Critical audit against L06 & Assignment 1 feedback, refactoring all Python files under 150 lines, adding `find_press_inquiries`, fixing HTML stripping & draft threading
- [`prompts/07_live_pr_tool_and_boundary_test.md`](prompts/07_live_pr_tool_and_boundary_test.md) — Live 7-tool verification, Gmail query bug fix in `find_press_inquiries`, and live safety-boundary refusal test
- [`prompts/08_live_triage_busy_and_boundary.md`](prompts/08_live_triage_busy_and_boundary.md) — Live `/mcp` verification, PR triage (`-in:drafts -in:sent`), busy-slot fallback with threaded draft, prompt-injection check, and send refusal

---

## Project Structure

Every Python module in `src/` and `tests/` is kept cleanly modular and strictly under 150 lines:

```text
assignment3/
├── server.py                         # Root entrypoint (`uv run server.py`)
├── pyproject.toml                    # Dependencies & pytest configuration (`uv`)
├── .gitignore                        # Blocks secrets, `.env`, `.agents/`, `.venv/`
├── prompts/                          # Numbered log of real LLM prompts
├── screenshots/                      # Live verification screenshots
├── reflection.md                     # Personal reflection & AI usage declaration
├── src/pr_coordinator/
│   ├── server.py                     # FastMCP server & 7 tool registrations
│   ├── google_client.py              # External OAuth loader & silent refresh
│   ├── gmail_parser.py               # MIME decoding & HTML/CSS/script stripping
│   ├── gmail_tools.py                # Gmail search, read, and threaded drafts
│   ├── pr_tools.py                   # PR-specific `find_press_inquiries` triage tool
│   ├── calendar_utils.py             # Jerusalem TZ parsing & busy-interval merging
│   └── calendar_tools.py             # Calendar list, free slots, and event creation
└── tests/
    ├── test_mcp_protocol.py          # Tool/prompt registration, safety & stdio JSON-RPC tests
    ├── test_google_client.py         # External credential loading & silent refresh tests
    ├── test_gmail_tools.py           # Gmail, HTML stripping, validation & threaded draft tests
    ├── test_pr_tools.py              # PR triage query hygiene, word-boundary & urgency tests
    └── test_calendar_tools.py        # Calendar pagination, TZ, free-slot merging & validation tests
```

---

## Setup & Usage

### Prerequisites
1. [`uv`](https://docs.astral.sh/uv/) installed and on `PATH`.
2. A private folder **outside** this repository (e.g., `C:\uoh\clients`) containing `client_secret*.json` (or `credentials.json`) and `token.json` authorized with:
   - `https://www.googleapis.com/auth/gmail.readonly`
   - `https://www.googleapis.com/auth/gmail.compose`
   - `https://www.googleapis.com/auth/calendar`

### Install & Run
```powershell
uv sync
$env:GOOGLE_PRIVATE_DIR = "C:\path\to\your\private-clients"
uv run server.py
```

### MCP Client Registration Example (`.agents/mcp_config.json` / Claude / Cursor)
```json
{
  "mcpServers": {
    "pr-coordinator": {
      "command": "uv",
      "args": ["run", "--directory", "C:\\path\\to\\assignment3", "server.py"],
      "env": {
        "GOOGLE_PRIVATE_DIR": "C:\\path\\to\\your\\private-clients"
      }
    }
  }
}
```

### Run Automated Tests
```powershell
uv run pytest -v
```
