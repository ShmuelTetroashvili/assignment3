"""Tests for PR-specific inquiry discovery, query hygiene, and classification."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from pr_coordinator.pr_tools import (
    PR_GUIDELINES_URI,
    PR_SEARCH_TERMS,
    build_pr_triage_prompt,
    classify_pr_email,
    find_press_inquiries_impl,
    get_pr_guidelines,
)


class TestPrTriageTools:
    def test_search_terms_are_valid_gmail_syntax_and_cover_hebrew_english(self) -> None:
        assert '\\"' not in PR_SEARCH_TERMS
        assert PR_SEARCH_TERMS.count('"') % 2 == 0
        for expected in ("אמברגו", "בלעדי", "פודקאסט", "תקשורת", "דחוף", "exclusive", "podcast"):
            assert expected in PR_SEARCH_TERMS

    def test_classify_avoids_english_substring_false_positives(self) -> None:
        category, urgency, matched = classify_pr_email(
            subject="WordPress immediate security update",
            snippet="Express shipping confirmation for solar panel order",
        )
        assert category == "unclassified"
        assert urgency == "normal"
        assert matched == []

    def test_classify_supports_hebrew_prefixes_and_urgency(self) -> None:
        category, urgency, matched = classify_pr_email(
            subject="פנייה דחופה לראיון בפודקאסט",
            snippet="שיחה על הקמפיין החדש של המותג",
        )
        assert category == "interview"
        assert urgency == "high"
        assert "ראיון" in matched
        assert "דחופה" in matched

    def test_find_press_inquiries_excludes_noise_promotions_social_and_prioritizes_embargo(self) -> None:
        service = MagicMock()
        msgs = service.users.return_value.messages.return_value
        msgs.list.return_value.execute.return_value = {
            "messages": [
                {"id": "m1", "threadId": "t1"},
                {"id": "m2", "threadId": "t2"},
                {"id": "m3", "threadId": "t3"},
            ]
        }
        msgs.get.return_value.execute.side_effect = [
            {
                "id": "m1",
                "threadId": "t1",
                "snippet": "Brand partnership for winter campaign",
                "payload": {"headers": [{"name": "Subject", "value": "Campaign Collaboration"}]},
            },
            {
                "id": "m2",
                "threadId": "t2",
                "snippet": "Strict embargo deadline today at 17:00",
                "payload": {"headers": [{"name": "Subject", "value": "Embargo Press Release"}]},
            },
            {
                "id": "m3",
                "threadId": "t3",
                "snippet": "Express shipping update for your order",
                "payload": {"headers": [{"name": "Subject", "value": "WordPress newsletter"}]},
            },
        ]
        result = find_press_inquiries_impl(service, days_back=7, max_results=5)
        sent_query = msgs.list.call_args.kwargs["q"]
        assert "-in:drafts -in:sent" in sent_query
        assert "-category:promotions -category:social" in sent_query
        assert "newer_than:7d" in sent_query
        assert result["count"] == 2
        assert result["high_urgency_count"] == 1
        assert "unclassified" not in result["category_counts"]
        assert [item["message_id"] for item in result["inquiries"]] == ["m2", "m1"]
        assert result["inquiries"][0]["category"] == "embargo"
        assert result["inquiries"][1]["category"] == "campaign_collaboration"

    def test_guidelines_and_prompt_reference_resource(self) -> None:
        guidelines = get_pr_guidelines()
        assert "Embargo" in guidelines
        assert "Asia/Jerusalem" in guidelines
        prompt = build_pr_triage_prompt(days_back=10)
        assert PR_GUIDELINES_URI in prompt
        assert "10 days" in prompt

    def test_find_press_inquiries_rejects_bool_days_back(self) -> None:
        with pytest.raises(ValueError, match="days_back"):
            find_press_inquiries_impl(MagicMock(), days_back=True)
