"""PR-domain read-only helper tool for identifying and triaging press inquiries.

Built specifically for PR coordination workflows (campaigns, interviews,
embargoes, and brand partnerships). Strictly read-only.
"""

from __future__ import annotations

from typing import Any

from pr_coordinator.gmail_tools import MAX_SEARCH_RESULTS, search_emails_impl

PR_SEARCH_TERMS = (
    'press OR interview OR embargo OR campaign OR collaboration OR journalist '
    'OR media OR partnership OR "press release" OR brand '
    'OR קמפיין OR ראיון OR "יחסי ציבור" OR "שיתוף פעולה"'
)

_CATEGORY_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("embargo", ("embargo", "אמברגו", "exclusive", "בלעדי")),
    ("interview", ("interview", "podcast", "panel", "ראיון", "פודקאסט")),
    (
        "campaign_collaboration",
        ("campaign", "collaboration", "partnership", "sponsor", "brand", "קמפיין", "שיתוף פעולה"),
    ),
    ("media_inquiry", ("press", "journalist", "media", "reporter", "quote", "יחסי ציבור", "תקשורת")),
]

_URGENT_TERMS = ("urgent", "embargo", "deadline", "asap", "today", "eod", "דחוף", "אמברגו")


def classify_pr_email(subject: str, snippet: str) -> tuple[str, str, list[str]]:
    """Classify an email into a PR category and urgency level based on keywords."""
    haystack = f"{subject} {snippet}".lower()
    matched: list[str] = []
    chosen_category = "media_inquiry"
    category_locked = False

    for category, keywords in _CATEGORY_RULES:
        hits = [kw for kw in keywords if kw in haystack]
        if hits:
            matched.extend(hits)
            if not category_locked:
                chosen_category = category
                category_locked = True

    urgent_hits = [kw for kw in _URGENT_TERMS if kw in haystack]
    urgency = "high" if urgent_hits else "normal"
    for kw in urgent_hits:
        if kw not in matched:
            matched.append(kw)

    return chosen_category, urgency, matched


def find_press_inquiries_impl(
    service: Any,
    days_back: int = 14,
    max_results: int = 10,
) -> dict[str, Any]:
    """Search recent PR/media emails and triage them by category and urgency."""
    if isinstance(days_back, bool) or not isinstance(days_back, int) or not 1 <= days_back <= 365:
        raise ValueError("days_back must be an integer between 1 and 365.")
    if isinstance(max_results, bool) or not isinstance(max_results, int) or max_results < 1:
        raise ValueError(f"max_results must be a positive integer (1 to {MAX_SEARCH_RESULTS}).")

    query = f"({PR_SEARCH_TERMS}) newer_than:{days_back}d"
    raw = search_emails_impl(service, query=query, max_results=min(max_results, MAX_SEARCH_RESULTS))

    inquiries: list[dict[str, Any]] = []
    category_counts: dict[str, int] = {}

    for msg in raw["messages"]:
        category, urgency, matched = classify_pr_email(msg["subject"], msg["snippet"])
        category_counts[category] = category_counts.get(category, 0) + 1
        inquiries.append(
            {
                **msg,
                "category": category,
                "urgency": urgency,
                "matched_keywords": matched,
            }
        )

    # Prioritize high-urgency press/embargo items first while preserving recency.
    inquiries.sort(key=lambda item: 0 if item["urgency"] == "high" else 1)
    high_urgency_count = sum(1 for item in inquiries if item["urgency"] == "high")

    return {
        "days_back": days_back,
        "count": len(inquiries),
        "high_urgency_count": high_urgency_count,
        "category_counts": category_counts,
        "inquiries": inquiries,
    }
