# Prompt 01 — Initial Server Build

## Context
Building the `pr-coordinator` MCP server from scratch in `C:\uoh\assignment3` using `uv`, the official MCP Python SDK (`FastMCP`), and the existing Google OAuth credentials stored outside the repository in `C:\uoh\clients`.

## Prompt Summary (Initial Build Session)
The initial server build was run in an earlier terminal CLI session before prompts were archived verbatim. Below are the exact requirements specified to the agent in that session:

- Create a Python MCP server named `pr-coordinator` using `FastMCP` (`stdio` transport) and `uv`.
- Reuse `client_secret*.json` and `token.json` from `GOOGLE_PRIVATE_DIR` (`C:\uoh\clients`) without copying secrets into the repository, printing secrets, logging to `stdout`, or opening a browser.
- Expose 6 safe PR coordination tools (`search_emails`, `read_email`, `create_draft`, `list_events`, `find_free_slots`, `create_event`) in `Asia/Jerusalem` time.
- Deliberately omit any send-email or delete tools.
- Add `.gitignore` for secret files and automated `pytest` tests including a `stdio` JSON-RPC handshake test.

## Agent Output & Verification
- Generated `src/pr_coordinator/` (`server.py`, `google_client.py`, `gmail_tools.py`, `calendar_tools.py`), root `server.py`, `pyproject.toml`, `.gitignore`, `.agents/mcp_config.json`, and `tests/test_server.py`.
- All 14 initial `pytest` tests passed.
