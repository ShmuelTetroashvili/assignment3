# pr-coordinator MCP Server

An MCP (Model Context Protocol) server built with the official MCP Python SDK (`FastMCP`), managed and run with `uv` over the `stdio` transport. It assists with PR coordination across **Gmail** (read & draft only) and **Google Calendar** in the **Asia/Jerusalem** time zone.

## Safety & Security Guarantees

- **No destructive or irreversible actions**: There is **no** tool to send emails, delete emails, or delete calendar events. `create_draft` only creates a Gmail draft (`sent=False`) for manual review.
- **External credentials only**: Reuses your existing Google OAuth client file (`client_secret*.json` or `credentials.json`) and `token.json` directly from the directory pointed to by the `GOOGLE_PRIVATE_DIR` environment variable (e.g., `C:\uoh\clients`).
- **No secret leakage**: Never copies credential files into this repository, never prints tokens or secrets, and never writes logs to `stdout` (which is reserved for MCP `stdio` JSON-RPC traffic).
- **Headless / no browser**: The server never opens a browser or starts an interactive OAuth login flow. If `token.json` is expired, it refreshes silently using its `refresh_token`; if re-authorization is required, you refresh `token.json` externally.

---

## Tools Reference

The `pr-coordinator` server exposes **6 tools** over MCP (`stdio`):

| Tool | Service | Access Level | Parameters | What It Does |
| --- | --- | --- | --- | --- |
| `search_emails` | Gmail | Read-only | `query: str`, `max_results: int = 10` | Searches Gmail messages using standard Gmail query syntax (e.g., `campaign collaboration`, `from:press@example.com`, `newer_than:7d`) and returns metadata summaries (`message_id`, `thread_id`, `subject`, `from`, `to`, `date`, `snippet`). |
| `read_email` | Gmail | Read-only | `message_id: str` | Fetches the full headers (`from`, `to`, `cc`, `subject`, `date`), Gmail labels, decoded plain-text body (including MIME/HTML fallback), and attachment metadata of a specific message. |
| `create_draft` | Gmail | Safe Write (Draft only) | `to: str`, `subject: str`, `body: str` | Saves a plain-text **draft** email to the user's Gmail Drafts folder and returns `draft_id`, `message_id`, and `sent=False`. Never sends emails. |
| `list_events` | Google Calendar | Read-only | `days_ahead: int = 7` | Lists upcoming non-cancelled events on the primary Google Calendar for the next `days_ahead` days (1–365) in `Asia/Jerusalem` time, including event metadata, links, and attendees. |
| `find_free_slots` | Google Calendar | Read-only | `date: str`, `duration_minutes: int = 30` | Inspects the primary calendar on `date` (`YYYY-MM-DD`) during working hours (`09:00–18:00 Asia/Jerusalem`), merges overlapping busy blocks (ignoring cancelled and transparent/"Free" events), and returns continuous free slots of at least `duration_minutes`. |
| `create_event` | Google Calendar | Safe Write (Create only) | `title: str`, `start: str`, `end: str`, `description: str = ""` | Creates a new calendar event on the primary calendar in `Asia/Jerusalem` time. Naive ISO 8601 timestamps (e.g., `2026-12-01T11:00:00`) are interpreted in `Asia/Jerusalem`, and `end` is validated to be strictly after `start`. |

---

## Tools Deliberately Left Out (and Why)

We intentionally omitted **email sending** and **deletion** tools from this MCP server to enforce a **least-privilege, human-in-the-loop** security model:

1. **No Send Email Tool (`send_email` / `send_draft`)**
   - **Why omitted:** Sending an email is irreversible and immediately visible to external contacts (journalists, partners, PR agencies, clients). In PR coordination, a hallucinated meeting time, inaccurate claim, wrong tone, or premature leak of embargoed details can cause serious reputational harm.
   - **How it is mitigated:** The server only provides `create_draft`, which calls Gmail's `users().drafts().create(...)` API and never calls `messages().send(...)` or `drafts().send(...)`. Every outgoing message stays in Gmail Drafts until a human reviews and sends it manually.

2. **No Delete Email Tool (`delete_email` / `trash_email`)**
   - **Why omitted:** Deleting or trashing emails risks permanently losing important correspondence, client approvals, or audit trails. It also limits the blast radius of **indirect prompt injection**—malicious instructions embedded inside an untrusted incoming email cannot trick the agent into wiping the inbox.

3. **No Delete Calendar Event Tool (`delete_event`)**
   - **Why omitted:** Deleting existing calendar events can disrupt real commitments and automatically send cancellation notices to external attendees. Limiting calendar writes to `create_event` ensures the agent can schedule new meetings without destroying existing ones.

**Multi-layer enforcement:**
- **Tool surface (`src/pr_coordinator/server.py`):** Only the 6 safe tools above are registered with `FastMCP`.
- **API layer (`src/pr_coordinator/gmail_tools.py`, `src/pr_coordinator/calendar_tools.py`):** No send or delete API endpoints are implemented.
- **Automated tests (`tests/test_server.py`):** Explicit assertions verify that no registered tool name contains `"send"` or `"delete"` and that `create_draft` never invokes Gmail's send endpoints.

---

## Prompts Used to Build and Run the Server

### 1. Building the Server (Initial Scaffolding Session)

> _Note: The initial `pr-coordinator` codebase (`src/pr_coordinator/`, `server.py`, `tests/test_server.py`, and `.agents/mcp_config.json`) was generated in an earlier build session. If you would like the verbatim initial build prompt recorded here, paste it below._

- **Build specifications implemented:**
  - Build a Python MCP server named `pr-coordinator` using `FastMCP` (`stdio` transport) and `uv`.
  - Expose 6 safe PR coordination tools (`search_emails`, `read_email`, `create_draft`, `list_events`, `find_free_slots`, `create_event`) in the `Asia/Jerusalem` time zone.
  - Deliberately omit send-email and delete tools.
  - Read OAuth credentials strictly from `GOOGLE_PRIVATE_DIR` without copying secrets into the repository, printing secrets, logging to `stdout`, or launching a browser from the server.
  - Add automated `pytest` unit tests and a `stdio` JSON-RPC handshake test.

### 2. Running the Server & Troubleshooting OAuth (Verification Session)

1. **First end-to-end run prompt (surfaced HTTP 403 missing Gmail scopes):**
   > `Check my latest email about a campaign collaboration, see if I am free at the requested time in my calendar, book the meeting if I'm free, and prepare a polite draft reply`

2. **Re-authenticating Google OAuth externally with Gmail + Calendar scopes:**
   > `Delete C:\uoh\clients\token.json, check the exact scopes required by google_auth.py in this project (making sure gmail.readonly, gmail.compose, and calendar are included), and run a quick one-time uv Python command to open the browser, re-authenticate using client_secret*.json from C:\uoh\clients, and save the new token.json there.`

3. **Troubleshooting browser auto-launch during OAuth consent:**
   > `the browser did not open`

4. **Re-running the end-to-end PR coordination workflow after token refresh:**
   > `Check my latest email about a campaign collaboration, see if I am free at the requested time in my calendar, book the meeting if I'm free, and prepare a polite draft reply`

5. **Re-checking after sending the test campaign collaboration email:**
   > `check again now`

6. **Updating documentation and writing the reflection:**
   > `Update README.md so it clearly includes: 1. All the prompts we used to build and run the server. 2. A table of all tools in our server and what each one does. 3. A dedicated section explaining which tools we deliberately left out (send email and delete) and why. Also create reflection.md with sections covering what we built, how we verified the output, challenges we solved, and what we learned, plus a section for our AI usage declaration.`

---

## Prerequisites

1. [`uv`](https://docs.astral.sh/uv/) installed and available on `PATH`.
2. A private directory outside this repository (for example `C:\uoh\clients`) containing:
   - `token.json` (authorized Google OAuth user credentials)
   - `client_secret*.json` (or `credentials.json`)
3. Required Google OAuth scopes in `token.json`:
   - `https://www.googleapis.com/auth/gmail.readonly` (required for `search_emails` and `read_email`)
   - `https://www.googleapis.com/auth/gmail.compose` (required for `create_draft`)
   - `https://www.googleapis.com/auth/calendar.events` or `https://www.googleapis.com/auth/calendar` (required for `list_events`, `find_free_slots`, and `create_event`)

> **Note:** If your `token.json` does not include `gmail.readonly` or `gmail.compose`, Gmail tools will return a clear HTTP 403 permission error until `token.json` is re-authorized externally with those scopes.

## Installation

From the project folder (`C:\uoh\assignment3`):

```powershell
uv sync
```

## Running the Server

Set `GOOGLE_PRIVATE_DIR` and launch the MCP server over `stdio` using `uv`:

```powershell
$env:GOOGLE_PRIVATE_DIR = "C:\uoh\clients"
uv run pr-coordinator
```

You can also run it via the root script:

```powershell
$env:GOOGLE_PRIVATE_DIR = "C:\uoh\clients"
uv run server.py
```

### MCP Client Configuration Example

Add `pr-coordinator` to your MCP client configuration (for example, `.agents/mcp_config.json`, Claude Desktop, or Cursor):

```json
{
  "mcpServers": {
    "pr-coordinator": {
      "command": "uv",
      "args": [
        "run",
        "--directory",
        "C:\\uoh\\assignment3",
        "server.py"
      ],
      "env": {
        "GOOGLE_PRIVATE_DIR": "C:\\uoh\\clients"
      }
    }
  }
}
```

## Running Tests

```powershell
uv run pytest
```
