#!/usr/bin/env bash
# Ethics gate: privacy (no secrets or private files) + honesty (every reported output regenerates from the committed logs).
set -u
cd "$(git rev-parse --show-toplevel)"
fail=0
pass() { echo "  PASS    $1"; }
bad()  { echo "  FAIL    $1"; fail=1; }

echo "== Privacy =="
for pat in 'AIza[0-9A-Za-z_-]{30,}' 'sk-ant-[0-9A-Za-z_-]{20,}' 'ANTHROPIC_API_KEY=[A-Za-z0-9]' 'GEMINI_API_KEY=[A-Za-z0-9]'; do
  hits=$(git rev-list --all | while read -r rev; do git grep -l -E "$pat" "$rev" -- . ':(exclude).env.example' ':(exclude)scripts/ethics_gate.sh' 2>/dev/null; done | wc -l | tr -d ' ')
  if [ "$hits" = 0 ]; then pass "no '$pat' in any commit"; else bad "'$pat' found in $hits file version(s)"; fi
done
tracked=$(git ls-files | grep -E '(^|/)\.env$|\.pem$|id_rsa|credentials\.json' || true)
if [ -z "$tracked" ]; then pass "no .env, key or credential files tracked"; else bad "tracked sensitive files: $tracked"; fi
if git check-ignore -q .env && git check-ignore -q promptfoo-trial/.env; then pass ".env files are gitignored"; else bad ".env files not ignored"; fi
untracked=$(git ls-files --others --exclude-standard)
if [ -z "$untracked" ]; then pass "no untracked files outside .gitignore"; else echo "  REVIEW  untracked (check none is private): $untracked"; fi
creds=$(cat results/claude/*.jsonl | grep -c credential_expires_at || true)
if [ "$creds" = 0 ]; then pass "no credential fields in the Claude logs"; else bad "credential_expires_at found $creds times"; fi

echo "== Honesty =="
T=$(mktemp -d); export JUDGECHECK_RUN_LOG="$T/RUN_LOG.md"
cp results/manual_reason_coding.csv "$T/coding.csv"
python -m judgecheck analyze --out "$T/a.json" --table "$T/t.md" --coding "$T/coding.csv" >/dev/null 2>&1 || bad "Gemini analyze failed"
python -m judgecheck analyze --backend claude --out "$T/ca.json" --table "$T/ct.md" >/dev/null 2>&1 || bad "Claude analyze failed"
python -m judgecheck compare --out "$T/x.md" >/dev/null 2>&1 || bad "compare failed"
for pair in "t.md:results/results_table.md" "ct.md:results/claude/results_table.md" "ca.json:results/claude/analysis.json" "x.md:results/claude/cross_model.md"; do
  f="${pair%%:*}"; c="${pair#*:}"
  if cmp -s "$T/$f" "$c"; then pass "$c regenerates byte-identically"; else bad "$c differs from the regenerated output"; fi
done
if python - "$T/a.json" results/analysis.json <<'PY'
import json, sys
a, b = (json.load(open(p)) for p in sys.argv[1:])
for d in (a, b):
    d.pop("manual_coding_sheet_written", None)
sys.exit(0 if a == b else 1)
PY
then pass "results/analysis.json regenerates (ignoring the manual_coding_sheet_written flag)"; else bad "results/analysis.json differs"; fi
rm -rf "$T"
echo
if [ "$fail" = 0 ]; then echo "ETHICS GATE: PASS"; else echo "ETHICS GATE: FAIL"; fi
exit $fail
