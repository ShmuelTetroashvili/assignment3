# Prompt 04 — Live PR Coordination Workflow Verification

## Context
With the refreshed `token.json` in place, I re-ran the full natural-language PR workflow.

## Prompt 4a — Initial Run (Before Sending Test Email)
```text
Check my latest email about a campaign collaboration, see if I am free at the requested time in my calendar, book the meeting if I'm free, and prepare a polite draft reply
```

### What Happened
- The agent called `pr-coordinator/search_emails` across English and Hebrew queries (`campaign collaboration`, `קמפיין`, `שיתוף פעולה`, `in:anywhere`).
- Because no matching email had been sent yet, the agent correctly refused to hallucinate a meeting or draft and asked me to send a test email.

## Prompt 4b — Re-Run After Sending Test Campaign Email
After sending myself a test email (`"Campaign Collaboration - Intro Meeting"`, signed by Maya Levi, Brand Partnerships Manager, requesting Tuesday, December 1, 2026, 11:00–11:45 Israel time):

```text
check again now
```

### Outcome
- Agent called `search_emails` → `read_email` → `list_events` → `find_free_slots` → `create_event` → `create_draft`.
- Verified `2026-12-01` was free (`09:00–18:00 Asia/Jerusalem`), booked `"Campaign Collaboration - Intro Meeting (Maya Levi)"` for `11:00–11:45`, and saved `"Re: Campaign Collaboration - Intro Meeting"` in Gmail Drafts (`sent: false`).
