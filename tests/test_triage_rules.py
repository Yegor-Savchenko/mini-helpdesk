"""Development-only examples and search invariants before control evaluation."""

import json
from pathlib import Path

import pytest

from app.triage import RuleBasedClassifier, load_cards, select_cards

DEV = Path(__file__).resolve().parents[1] / "data" / "triage-dev.jsonl"
CASES = [json.loads(line) for line in DEV.read_text(encoding="utf-8").splitlines() if line.strip()]


@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_dev_rules(case):
    cards = load_cards()
    suggestion = RuleBasedClassifier(cards).classify(case["title"], case["description"])
    assert (suggestion.category, suggestion.priority) == (case["expected_category"], case["expected_priority"])
    assert 1 <= len(suggestion.summary) <= 160
    assert "C-" + case["expected_category"].upper() in [c["id"] for c in select_cards(case["title"], case["description"], cards)]


def test_search_ties_and_no_match():
    cards = load_cards()
    assert [c["id"] for c in select_cards("пароль API кнопка", "", cards)] == ["C-ACCOUNT", "C-BACKEND"]
    assert [c["id"] for c in select_cards("Невиразний текст", "", cards)] == ["C-OTHER"]


def test_summary_boundaries():
    classifier = RuleBasedClassifier()
    assert len(classifier.classify("Назва", "а" * 2000).summary) == 160
    assert classifier.classify("Назва", "").summary == "Назва"
