# Prompt 09 — Noise Filtering, Past-Slot Guard, RFC 2822 Threading & `pr://guidelines` Resource

## Context
Live testing in Prompt 08 surfaced two real-world issues: marketing newsletters containing `utm_campaign` URLs matched Gmail's full-text search and fell back to `category: "media_inquiry"` even with zero matched keywords, and `find_free_slots` needed to avoid proposing past hours on the current day. In addition, adding RFC 2822 `In-Reply-To`/`References` headers and a PR-specific MCP Resource (`pr://guidelines`) deepened both reliability and domain fit.

## Prompt (CLI)
```text
Fix three code issues and add a PR-domain MCP resource, keeping every Python file strictly under 150 lines:
1. In find_press_inquiries (pr_tools.py), exclude promotions/social (-category:promotions -category:social), return "unclassified" instead of "media_inquiry" when no keywords match, and filter out unclassified noise from results.
2. In find_free_slots (calendar_tools.py), when date is today in Asia/Jerusalem, do not return free slots that have already passed.
3. In read_email and create_draft (gmail_parser.py / gmail_tools.py), expose the Message-ID header and support an optional in_reply_to parameter to set RFC 2822 In-Reply-To and References headers for proper email threading.
4. Add a read-only MCP resource at URI "pr://guidelines" exposing concise PR/media response & embargo guidelines, and reference it in pr_inbox_triage.
5. Update pytest tests (including stdio resources/list and resources/read checks), run pytest, and show me the diff before committing.
```

## Outcome (`f421bee`)
- Updated `src/pr_coordinator/` (`pr_tools.py`, `calendar_tools.py`, `gmail_parser.py`, `gmail_tools.py`, `server.py`) and `tests/` (`28 passed`), keeping every Python file under 150 lines.
- Added `resources/list` and `resources/read` verification to the real `stdio` subprocess test in `tests/test_mcp_protocol.py`.
