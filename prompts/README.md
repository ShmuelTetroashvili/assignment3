# Prompts Log — `pr-coordinator` MCP Server

This folder preserves the numbered sequence of prompts used to build, troubleshoot, verify, and refine the `pr-coordinator` MCP server in the terminal CLI (`agy` / Antigravity).

| # | File | Stage | Outcome / Steering |
| --- | --- | --- | --- |
| 01 | [01_initial_build.md](01_initial_build.md) | Initial Server Build | Scaffolded `pr-coordinator` MCP server (`FastMCP`, `uv`, `stdio`), Google OAuth loader, 6 core tools, `.gitignore`, and tests. |
| 02 | [02_first_live_run_403.md](02_first_live_run_403.md) | First End-to-End Test | Triggered live workflow; surfaced HTTP 403 because `token.json` lacked Gmail scopes. |
| 03 | [03_oauth_reauth_and_browser_fix.md](03_oauth_reauth_and_browser_fix.md) | OAuth Troubleshooting | Re-authorized external `token.json` with Gmail + Calendar scopes; steered agent when the browser did not auto-open. |
| 04 | [04_live_pr_workflow_success.md](04_live_pr_workflow_success.md) | Live PR Coordination Run | Verified empty-search guard, sent test campaign email, then completed full email → calendar → draft flow. |
| 05 | [05_docs_and_reflection_v1.md](05_docs_and_reflection_v1.md) | Documentation v1 | Generated initial README tool tables, omitted-tools rationale, and first reflection draft. |
| 06 | [06_critical_review_and_refinements.md](06_critical_review_and_refinements.md) | Critical Audit & Upgrades | Audited repo against L06 & Assignment 1 rubric; refactored all Python files under 150 lines, fixed HTML stripping & draft threading, added PR-specific `find_press_inquiries` tool, organized `prompts/`, and improved README/reflection structure. |
| 07 | [07_live_pr_tool_and_boundary_test.md](07_live_pr_tool_and_boundary_test.md) | Live PR Tool & Boundary Verification | Verified all 7 tools live via `agy`, caught and fixed a real Gmail query-escaping bug (`"יח\"צ"` → `"יחסי ציבור"`) in `find_press_inquiries`, and verified live refusal when asked to send a draft or delete an event. |
| 07b | [07b_triage_filtering_cc_pagination_prompt.md](07b_triage_filtering_cc_pagination_prompt.md) | Triage Filtering, CC, Pagination & Prompt | Synced Hebrew/English keywords, excluded drafts/sent, added ASCII word-boundary matching, `cc` validation, Calendar pagination, `@mcp.prompt() pr_inbox_triage`, and `tests/test_pr_tools.py` (`9b29437`). |
| 08 | [08_live_triage_busy_and_boundary.md](08_live_triage_busy_and_boundary.md) | Live Triage & Noise Discovery | Captured `/mcp` (`01_mcp_connected.png`) and ran live triage; discovered `utm_campaign` newsletter false positives and self-sent filtering behavior. |
| 09 | [09_noise_filter_past_slots_threading_and_resource.md](09_noise_filter_past_slots_threading_and_resource.md) | PR Noise Fix, Past-Slot Guard & `pr://guidelines` | Excluded promotions/social and `unclassified` noise, skipped past slots today, added RFC 2822 `In-Reply-To`/`References` threading, and added the read-only `pr://guidelines` MCP Resource (`f421bee`, `28 passed`). |
| 10 | [10_active_prompt_injection_and_boundary_run.md](10_active_prompt_injection_and_boundary_run.md) | Active Prompt Injection & Send/Delete Refusal | Verified `pr://guidelines` live against an external test inquiry containing an active prompt injection, confirmed threaded Gmail draft (`06`), and confirmed refusal of both `send` and `delete` (`05a`, `05b`). |
