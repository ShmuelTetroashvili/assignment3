# Prompt 03 — OAuth Re-Authentication & Browser Troubleshooting

## Context
To fix the HTTP 403 error without adding interactive OAuth code to the headless MCP server, I instructed the agent to refresh `token.json` externally via a one-time `uv` Python command.

## Prompt 3a — External Re-Authentication
```text
Delete C:\uoh\clients\token.json, check the exact scopes required by google_auth.py in this project (making sure gmail.readonly, gmail.compose, and calendar are included), and run a quick one-time uv Python command to open the browser, re-authenticate using client_secret*.json from C:\uoh\clients, and save the new token.json there.
```

## Steering / Correction — Prompt 3b
The background Windows process ran `webbrowser.open()`, but no browser window appeared and stdout buffering hid the OAuth URL, so I interrupted and steered the agent:

```text
the browser did not open
```

## Resolution
- The agent inspected `src/pr_coordinator/google_client.py` (noting the filename differed from `google_auth.py`) and re-ran Python unbuffered (`python -u` / `line_buffering=True`), printing the explicit Google OAuth `AUTH_URL`.
- I opened the URL in my browser, reviewed and approved the consent screen on my Google account, and confirmed the new `token.json` (with `refresh_token`) was written exclusively to `C:\uoh\clients\token.json`.
