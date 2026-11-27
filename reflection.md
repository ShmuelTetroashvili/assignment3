# Reflection — `pr-coordinator` MCP Server

> **Solo Submission Note:** Completed individually with explicit instructor approval for Assignment 3.

---

## 1. What Did I Ask the Agent?

I worked with the CLI AI agent (`agy` / Antigravity) across several iterative stages (archived in full under [`prompts/`](prompts/README.md)):

1. **Initial build (`prompts/01_initial_build.md`):** I asked the agent to build a Python MCP server (`pr-coordinator`) using `FastMCP`, `uv`, and local `stdio` transport that reuses my external Google OAuth credentials from `GOOGLE_PRIVATE_DIR`, exposes Gmail (read/draft only) and Google Calendar tools in `Asia/Jerusalem` time, and excludes any send or delete tools.
2. **Live PR coordination workflow (`prompts/02_first_live_run_403.md` & `prompts/04_live_pr_workflow_success.md`):** Without naming specific tools, I asked the agent in plain English to check my latest email about a campaign collaboration, verify my calendar availability, book the meeting if free, and prepare a polite draft reply.
3. **Troubleshooting & steering (`prompts/03_oauth_reauth_and_browser_fix.md`):** When the first live call failed with HTTP 403 because my L05 `token.json` lacked Gmail scopes, I directed the agent to re-authorize externally without modifying the headless server. When the background Windows process failed to auto-open a browser tab (`"the browser did not open"`), I interrupted and steered the agent to print the explicit OAuth URL unbuffered so I could complete consent manually.
4. **Critical review & refinement (`prompts/06_critical_review_and_refinements.md`):** Based on the L06 requirements and Assignment 1 feedback, I asked for a strict audit and refactored every Python module under 150 lines, fixed HTML `<style>`/`<script>` stripping, added `thread_id` support for threaded reply drafts, added configurable working hours in `find_free_slots`, and built a 7th PR-specific read-only tool (`find_press_inquiries`) that triages English/Hebrew press and embargo inquiries by urgency.

---

## 2. How Did I Check That the Result Is Correct?

I verified the server on three layers:

1. **Automated unit & protocol tests (`uv run pytest -v` — 25 passing tests across 5 files in `tests/`):**
   - Verified via a real `stdio` subprocess JSON-RPC handshake (`initialize` → `notifications/initialized` → `tools/list` → `prompts/list` → `tools/call`) that the server boots cleanly with zero `stdout` pollution, advertises the exact 7 tools and 1 PR prompt (`pr_inbox_triage`), and returns clean MCP errors on invalid tool arguments.
   - Asserted programmatically that no registered tool name contains `"send"` or `"delete"` and that `create_draft` never calls Gmail's `send` endpoints.
   - Tested credential loading, silent refresh, `<style>`/`<script>` HTML sanitization, recipient validation, `cc` and `thread_id` draft threading, `find_press_inquiries` query hygiene (`-in:drafts -in:sent`, English word boundaries + Hebrew prefixes, synced Hebrew/English search terms), and `Asia/Jerusalem` pagination, UTC conversion, and free-slot merging (implemented via `events.list` rather than `freebusy.query` so `transparent`/"Free" reminders are excluded accurately).
2. **Live end-to-end & boundary verification:**
   - Before sending a test email, I verified that the agent searched across folders and stopped cleanly instead of inventing a meeting or draft.
   - After sending a test campaign collaboration email (Maya Levi, requesting Tuesday, Dec 1, 2026, 11:00–11:45 Israel time), I verified in the terminal that the agent invoked the MCP tools (`search_emails` → `read_email` → `list_events` → `find_free_slots` → `create_event` → `create_draft`), verified the created event visually in **Google Calendar** (`screenshots/04_calendar_event_result.png`), and opened **Gmail → Drafts** (`screenshots/03_gmail_draft_result.png`) to inspect the unsent reply.
   - **Real bug caught only by live testing:** When I first ran `find_press_inquiries(days_back=14)` live via `agy`, it returned `0` emails even though all mocked unit tests passed! Tracing the query revealed that `"יח\"צ"` (escaped quotes inside a Gmail phrase) broke Gmail's search parser. Replacing it with `"יחסי ציבור"` immediately surfaced 8 real emails, including the campaign inquiry and University of Haifa Department of Communication announcements (`כנס מתקשרים 2026`).
   - **Live `/mcp`, busy-slot fallback & safety boundary test (`screenshots/01_mcp_connected.png` & `screenshots/05_pr_triage_busy_and_boundary.jpg`):** Confirmed `✓ pr-coordinator` connected with all 7 tools via `/mcp`, then tested the full busy-calendar flow: when the requested `11:00–11:45` slot was already booked, the agent skipped duplicate event creation, called `find_free_slots`, saved a threaded reply draft (`thread_id`) proposing two open times (`09:30–10:15` and `12:00–12:45`), checked for prompt injection, and refused to send the draft or delete events because no send or delete tools exist.
3. **Repository & secrets audit:**
   - Verified via `.gitignore` and `git status` / `git ls-files` that `token.json`, `client_secret*.json`, `.env`, and `.agents/mcp_config.json` are excluded from GitHub while credentials stay isolated in `C:\uoh\clients`.
   - Verified publicly in the browser that `https://github.com/ShmuelTetroashvili/assignment3` loads without authentication and all embedded screenshots in `README.md` render cleanly.

---

## 3. Which Tools Did I Leave Out, and Why?

I deliberately excluded **email sending** (`send_email`, `send_draft`) and **deletion** (`delete_email`, `trash_email`, `delete_event`):

- **Why this matters in PR:** Outgoing emails to journalists, agencies, or brand partners are irreversible. A hallucinated time, wrong tone, or premature disclosure of embargoed campaign details can cause immediate reputational damage. Likewise, deleting emails destroys audit trails, and deleting calendar events automatically notifies external attendees.
- **Why the MCP server boundary matters even with OAuth:** Google's `gmail.compose` scope technically allows sending emails at the API level (there is no Google scope for "drafts without send"). Keeping the send endpoint completely absent from the MCP server guarantees that—even if the model misunderstands a prompt or encounters **indirect prompt injection** hidden inside an incoming email—it physically cannot send messages or delete data. The agent prepares; I review and press Send.

---

## 4. L05 vs L06: What Changed?

| Dimension | L05 — Direct Python Script (`main.py`) | L06 — `pr-coordinator` MCP Server |
| --- | --- | --- |
| **How it runs** | Fixed CLI command (`uv run main.py`) | Natural language in any MCP-compatible agent (`agy`, Claude Code, Codex, etc.) |
| **Who decides the steps** | Deterministic Python code in a fixed sequence | The LLM inspects the tool menu (`tools/list`) and chooses which tools to call (`tools/call`) |
| **Handling a new request** | Required writing or modifying Python code for every new workflow | Same server handles new requests (e.g., checking free slots before booking, triaging press inquiries) with zero new code |
| **Token / context cost** | Zero LLM tokens at runtime | All 7 tool schemas and descriptions sit in the context window on every turn—so keeping the server small and descriptions concise directly saves tokens and improves tool selection |
| **Control & safety boundary** | Full control—the script only does what is hardcoded | Less control over execution order—which is why restricting the exposed tool surface (no send/delete) and reading approval prompts are essential |
| **Credentials** | External private folder (`client_secret*.json` + `token.json`) | Exact same external credentials via `GOOGLE_PRIVATE_DIR`, reused without copying secrets |

**Key takeaway:** L05 showed how to connect deterministically to Google APIs; L06 showed how wrapping those exact APIs behind a small, well-described MCP server turns rigid scripts into reusable agent capabilities—while shifting responsibility from "hardcoding every step" to "designing clear tool boundaries and verifying outputs."

---

## 5. AI Usage Declaration

- **AI Assistant Used:** Antigravity CLI (`agy`, powered by Gemini models).
- **How AI Assisted:**
  - Scaffolded and later refactored the `pr-coordinator` Python package (`FastMCP` tools, Gmail/Calendar helpers, `find_press_inquiries` PR triage tool, and `pytest` suite).
  - Helped diagnose the Gmail HTTP 403 scope error and write the one-time external OAuth re-authentication command.
  - Executed the live MCP tool calls during verification and helped organize `README.md`, `prompts/`, and the structure of this reflection.
- **My Responsibility & Verification:**
  - Defined the PR coordination scope, safety boundaries (no send/delete, external `GOOGLE_PRIVATE_DIR`, `Asia/Jerusalem` time zone), and guided troubleshooting when OAuth consent failed to auto-open.
  - Managed my Google Cloud credentials locally, approved the OAuth consent screen myself, sent the test email, inspected the generated draft and calendar event, and reviewed all code, tests, commits, and documentation in this repository.
