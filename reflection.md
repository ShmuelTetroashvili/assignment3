# Reflection — `pr-coordinator` MCP Server

## 1. What We Built

We built **`pr-coordinator`**, a Python Model Context Protocol (MCP) server using the official MCP SDK (`FastMCP`) over the `stdio` transport and managed with `uv`. The server acts as a safe PR coordination assistant bridging **Gmail** (read and draft only) and **Google Calendar** in the **Asia/Jerusalem** time zone.

The codebase is organized cleanly into focused modules:
- **`src/pr_coordinator/server.py` (and root `server.py`)**: Configures `FastMCP("pr-coordinator")`, directs all logging strictly to `stderr` (keeping `stdout` reserved for JSON-RPC traffic), and exposes exactly 6 tools: `search_emails`, `read_email`, `create_draft`, `list_events`, `find_free_slots`, and `create_event`.
- **`src/pr_coordinator/google_client.py`**: Loads OAuth credentials strictly from the external directory configured via `GOOGLE_PRIVATE_DIR` (`C:\uoh\clients`), merges client metadata from `client_secret*.json` when needed, silently refreshes expired access tokens using the stored `refresh_token`, and never copies secrets into the repository or opens a browser.
- **`src/pr_coordinator/gmail_tools.py`**: Implements read-only Gmail search/read (with recursive MIME parsing, base64url decoding, HTML-to-text fallback, and attachment metadata) and draft-only email creation (`sent=False`).
- **`src/pr_coordinator/calendar_tools.py`**: Implements upcoming event listing, workday free-slot discovery (`09:00–18:00 Asia/Jerusalem`, interval merging, filtering out cancelled and `transparent`/"Free" events), and calendar event creation with ISO 8601 parsing.
- **`tests/test_server.py`**: Provides automated unit tests and a real `stdio` MCP protocol handshake test.

Most importantly, we deliberately designed the server with **no send-email tool and no delete tools** (neither for Gmail nor Google Calendar) so that external communications always require human review and inbox/calendar history cannot be accidentally destroyed.

---

## 2. How We Verified the Output

We verified the server at two levels: automated unit/protocol tests and a live end-to-end PR coordination run against real Gmail and Google Calendar accounts.

### Automated Verification (`pytest`)
- Verified that `FastMCP` registers the exact 6 expected tools and that no tool name contains `"send"` or `"delete"`.
- Verified the real MCP `stdio` JSON-RPC lifecycle (`initialize` → `notifications/initialized` → `tools/list`) in a subprocess.
- Verified credential loading, missing-env/missing-token errors without launching a browser, silent token refresh, Gmail MIME decoding, draft-only API calls (asserting `send` is never called), HTTP 403 error messaging, and Google Calendar interval merging and `Asia/Jerusalem` timestamp handling.

### Live End-to-End Verification
We registered `pr-coordinator` via `.agents/mcp_config.json` with `GOOGLE_PRIVATE_DIR=C:\uoh\clients` and tested the full PR coordination workflow using a realistic campaign collaboration email:
1. **Email Discovery & Reading (`search_emails`, `read_email`):** Located and read `"Campaign Collaboration - Intro Meeting"` (signed by Maya Levi, Brand Partnerships Manager), extracting the request for a 45-minute intro meeting on **Tuesday, December 1, 2026, at 11:00 AM (Israel time)**.
2. **Calendar Availability Check (`list_events`, `find_free_slots`):** Verified upcoming events and specifically checked `2026-12-01` for a 45-minute slot—confirming the day was completely open (`09:00–18:00 Asia/Jerusalem`, `busy_blocks_count: 0`).
3. **Meeting Booking (`create_event`):** Created `"Campaign Collaboration - Intro Meeting (Maya Levi)"` for `2026-12-01T11:00:00+02:00` to `2026-12-01T11:45:00+02:00` (`Asia/Jerusalem`) and confirmed the returned `event_id` and Google Calendar link.
4. **Draft Reply Creation (`create_draft`):** Created a polite reply (`Re: Campaign Collaboration - Intro Meeting`) saved in Gmail Drafts (`sent: false`), ready for manual review and sending.

---

## 3. Challenges We Solved

1. **Gmail HTTP 403 Permission Error (Missing OAuth Scopes):**
   - On our first live test, `list_events` worked against Google Calendar, but `search_emails` returned HTTP 403 because the pre-existing `C:\uoh\clients\token.json` lacked `gmail.readonly` and `gmail.compose`.
   - Because the MCP server is intentionally headless (never opens a browser), we resolved this cleanly outside the server: we inspected `src/pr_coordinator/google_client.py` and `README.md`, deleted the old `C:\uoh\clients\token.json`, and ran a one-time `uv run --with google-auth-oauthlib` helper script requesting `gmail.readonly`, `gmail.compose`, and `calendar` with `access_type="offline"` and `prompt="consent"` so a durable `refresh_token` was saved.

2. **Browser Not Auto-Opening During One-Time OAuth Flow:**
   - When running the one-time OAuth script from a background Windows process, `webbrowser.open()` did not open a browser tab automatically, and Python's stdout buffering hid the authorization URL from the live log.
   - We fixed this by launching Python unbuffered (`python -u` with `line_buffering=True`) and printing the explicit `AUTH_URL`, allowing direct completion of Google OAuth consent against the local callback server (`http://localhost:51674/`).

3. **Keeping Credentials Outside the Repository & Sandbox:**
   - Keeping `client_secret*.json` and `token.json` in `C:\uoh\clients` (outside `C:\uoh\assignment3`) ensured zero secrets entered the workspace. Only the one-time external token deletion and OAuth local callback needed elevated access outside the sandbox, while the MCP server and tests stayed completely self-contained.

4. **Handling Missing Matches Gracefully:**
   - Before the test email was sent, the agent searched across multiple English and Hebrew queries (`in:anywhere`) and stopped cleanly without inventing a meeting or creating a speculative draft. Once the test email arrived, the full workflow completed accurately on the first pass.

5. **Time Zone Consistency on Windows:**
   - Included `tzdata` in `pyproject.toml` so Python's `zoneinfo.ZoneInfo("Asia/Jerusalem")` works reliably on Windows without relying on OS timezone databases, and normalized all naive and offset-aware ISO 8601 timestamps to `Asia/Jerusalem`.

---

## 4. What We Learned

- **Safety-by-design beats relying on prompts alone:** Excluding `send_email` and `delete_*` tools at the MCP server boundary guarantees that even if an LLM misunderstands an instruction—or encounters prompt injection in an incoming email—it physically cannot send unreviewed messages or delete user data.
- **Decoupling authentication from MCP runtime is essential:** Keeping the MCP server strictly headless (silent token refresh only, logging only to `stderr`) prevents interactive prompts or stray print statements from corrupting the `stdio` JSON-RPC stream.
- **Helpful API error messages accelerate debugging:** Formatting Google `HttpError` 403 responses into clear messages naming the exact missing scopes (`gmail.readonly`, `gmail.compose`) made diagnosing the OAuth issue immediate.
- **Mocked tests and live tests catch different classes of bugs:** Unit tests verified MIME decoding, interval merging, and protocol conformance quickly and deterministically, while live end-to-end runs uncovered real OAuth scope and Windows browser-launch issues that mocks cannot reproduce.

---

## 5. AI Usage Declaration

- **AI Assistant Used:** Antigravity (powered by Gemini models).
- **Scope of AI Assistance:**
  - Assisted with designing and implementing the `pr-coordinator` MCP server (`FastMCP` tool definitions, Gmail and Google Calendar API integrations, external credential loader, and `pytest` test suite).
  - Assisted with diagnosing the Gmail HTTP 403 scope error, creating a temporary one-time `uv` Python OAuth re-authentication script, and troubleshooting stdout buffering when the browser did not auto-open.
  - Executed the live MCP tool workflow (`search_emails`, `read_email`, `list_events`, `find_free_slots`, `create_event`, `create_draft`) to verify end-to-end behavior.
  - Assisted with updating `README.md` and drafting `reflection.md`.
- **Human Responsibility & Verification:**
  - Defined the project requirements, PR coordination workflow, and safety boundaries (no send/delete tools, external credentials directory, `Asia/Jerusalem` time zone).
  - Managed Google Cloud OAuth credentials locally in `C:\uoh\clients`, personally reviewed and granted permissions on Google's OAuth consent screen, sent the live test email, and verified the resulting calendar event and Gmail draft.
  - Reviewed and verified all generated code, automated tests, and written documentation.
