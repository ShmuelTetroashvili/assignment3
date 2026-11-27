# Prompts Log — `pr-coordinator` MCP Server

This folder preserves the numbered sequence of real prompts used to build, troubleshoot, verify, and refine the `pr-coordinator` MCP server in the terminal CLI (`agy` / Antigravity).

| # | File | Stage | Outcome / Steering |
| --- | --- | --- | --- |
| 01 | [01_initial_build.md](01_initial_build.md) | Initial Server Build | Scaffolded `pr-coordinator` MCP server (`FastMCP`, `uv`, `stdio`), Google OAuth loader, 6 core tools, `.gitignore`, and tests. |
| 02 | [02_first_live_run_403.md](02_first_live_run_403.md) | First End-to-End Test | Triggered live workflow; surfaced HTTP 403 because `token.json` lacked Gmail scopes. |
| 03 | [03_oauth_reauth_and_browser_fix.md](03_oauth_reauth_and_browser_fix.md) | OAuth Troubleshooting | Re-authorized external `token.json` with Gmail + Calendar scopes; steered agent when the browser did not auto-open. |
| 04 | [04_live_pr_workflow_success.md](04_live_pr_workflow_success.md) | Live PR Coordination Run | Verified empty-search guard, sent test campaign email, then completed full email → calendar → draft flow. |
| 05 | [05_docs_and_reflection_v1.md](05_docs_and_reflection_v1.md) | Documentation v1 | Generated initial README tool tables, omitted-tools rationale, and first reflection draft. |
| 06 | [06_critical_review_and_refinements.md](06_critical_review_and_refinements.md) | Critical Audit & Upgrades | Audited repo against L06 & Assignment 1 rubric; refactored all Python files under 150 lines, fixed HTML stripping & draft threading, added PR-specific `find_press_inquiries` tool, organized `prompts/`, and improved README/reflection structure. |
| 07 | [07_live_pr_tool_and_boundary_test.md](07_live_pr_tool_and_boundary_test.md) | Live PR Tool & Boundary Verification | Verified all 7 tools live via `agy`, caught and fixed a real Gmail query-escaping bug (`"יח\"צ"` → `"יחסי ציבור"`) in `find_press_inquiries`, and verified live refusal when asked to send a draft or delete an event. |
| 08 | [08_live_triage_busy_and_boundary.md](08_live_triage_busy_and_boundary.md) | Live Triage, Busy Slot, Threaded Draft & Refusal | Captured `/mcp` (`01_mcp_connected.png`) and verified `find_press_inquiries` (`-in:drafts -in:sent`), busy-calendar conflict handling without duplicate booking, threaded reply draft with 2 free slots, prompt-injection inspection, and send refusal (`05_pr_triage_busy_and_boundary.jpg`). |
