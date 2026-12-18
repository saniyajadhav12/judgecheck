"""Count malformed answers in a raw call log by parser reason (no verdicts or reasons shown).

Usage: python scripts/malformed_breakdown.py [results/claude/raw_calls.jsonl]
"""
import collections
import json
import sys

path = sys.argv[1] if len(sys.argv) > 1 else "results/claude/raw_calls.jsonl"
records = [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]
attempts = [r for r in records if r.get("record") == "attempt"]
bad = [r["parse"]["malformed_reason"] for r in attempts if r.get("parse") and not r["parse"]["ok"]]
print(f"{path}: {len(bad)} malformed of {len(attempts)} attempts")
for reason, n in collections.Counter(bad).most_common():
    print(f"{n:>4} x {reason[:120]}")
