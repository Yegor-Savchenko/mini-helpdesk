"""Evaluate frozen offline rules; expected labels never enter the classifier."""

import argparse
import csv
import json
import statistics
import subprocess
import sys
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.triage import PROMPT_VERSION, RuleBasedClassifier, load_cards, select_cards  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", choices=("dev", "test"), required=True)
    args = parser.parse_args()
    dataset = args.dataset
    source = ROOT / "data" / f"triage-{dataset}.jsonl"
    cases = [json.loads(line) for line in source.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(cases) == (4 if dataset == "dev" else 20)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    cards = load_cards()
    classifier = RuleBasedClassifier(cards)
    rows = []
    for case in cases:
        title, description = case["title"], case["description"]
        selected = [card["id"] for card in select_cards(title, description, cards)]
        start = perf_counter()
        suggestion = classifier.classify(title, description)
        elapsed = (perf_counter() - start) * 1000
        category_ok = suggestion.category == case["expected_category"]
        priority_ok = suggestion.priority == case["expected_priority"]
        rows.append(dict(id=case["id"], run_id=f"rules-{dataset}-v1", commit=commit,
                         provider="disabled", model="N/A", prompt_version=PROMPT_VERSION,
                         expected_category=case["expected_category"], expected_priority=case["expected_priority"],
                         category=suggestion.category, priority=suggestion.priority, summary=suggestion.summary,
                         source="rule_based", raw_valid="N/A", fallback_used=True, error_code="disabled",
                         provider_calls=0, latency_ms=elapsed, selected_card_ids=json.dumps(selected),
                         retrieved_card_ids="[]", category_ok=category_ok, priority_ok=priority_ok,
                         both_ok=category_ok and priority_ok,
                         hit_at_2="C-" + case["expected_category"].upper() in selected))
    target = ROOT / "reports" / "lr4"
    target.mkdir(parents=True, exist_ok=True)
    with (target / f"rules-{dataset}.csv").open("w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    metrics = {key: sum(row[key] for row in rows) for key in ("category_ok", "priority_ok", "both_ok", "hit_at_2")}
    metrics.update(n=len(rows), commit=commit, provider_calls=0, fallback_count=len(rows), raw_valid="N/A",
                   latency_median_ms=statistics.median(row["latency_ms"] for row in rows),
                   latency_max_ms=max(row["latency_ms"] for row in rows))
    (target / f"rules-{dataset}-metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    for row in rows:
        print(row["id"], row["category"], row["priority"], "OK" if row["both_ok"] else "MISMATCH")
    for key in ("category_ok", "priority_ok", "both_ok", "hit_at_2"):
        print(f"{key}: {metrics[key]}/{len(rows)}")
    print(f"RULES {dataset.upper()} COMPLETE")


if __name__ == "__main__":
    main()
