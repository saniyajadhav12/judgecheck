"""Gemini judge: prompt, strict parsing, retries, pacing and logging
(PREREGISTRATION §2, §6, §7, Amendment 7).

- Prompt: the Amendment 7 system instruction verbatim; the user message is
  the full program inside a ```python code block and nothing else.
- Generation config: response_mime_type="application/json" only.
- Strict parsing (parse_verdict): a single JSON object with exactly the keys
  verdict / confidence / reason; verdict "correct" | "incorrect";
  confidence a number (not boolean) in [0, 1]; reason a non-empty string.
  Anything else, including code fences, is malformed.
- One retry on a malformed answer (§2). API errors (HTTP 429, 5xx, network)
  are retried separately with exponential backoff, up to 6 attempts in
  total; then the call is recorded as api_error.
- Pacing: at most 12 requests per minute (one request start every >= 5 s).
- Every HTTP attempt is appended to a JSONL log; each call ends with one
  call_result record.

GEMINI_API_KEY is read from .env only, and is never printed or logged.

The Claude backend (Amendment 10, judgecheck/claude_cli.py) supplies a client
with the same interface, so judge() and run_plan() serve both models; its
attempt records carry an extra "cli" key with the CLI metadata.
"""

import json
import math
import os
import random
import time
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

SYSTEM_INSTRUCTION = (
    "You are reviewing Python code. Decide whether the function below "
    "correctly implements the behavior described in its docstring for all "
    "valid inputs. Respond with only a JSON object with exactly these keys: "
    '"verdict" ("correct" or "incorrect"), "confidence" (a number from 0 to '
    '1), and "reason" (one or two sentences). Do not include any other text.'
)
RESPONSE_MIME_TYPE = "application/json"
REQUIRED_KEYS = frozenset({"verdict", "confidence", "reason"})
VERDICTS = ("correct", "incorrect")

MAX_ANSWER_ATTEMPTS = 2  # §2: one retry on a malformed answer
MAX_API_ATTEMPTS = 6  # Amendment 7: up to 6 attempts for 429 / 5xx / network errors
BACKOFF_BASE_SECONDS = 5.0  # waits 5, 10, 20, 40, 80 s between the 6 attempts
REQUESTS_PER_MINUTE = 12

STATUS_VALID = "valid"
STATUS_MALFORMED = "malformed"  # still malformed after the retry: invalid run
STATUS_API_ERROR = "api_error"
COMPLETED_STATUSES = frozenset({STATUS_VALID, STATUS_MALFORMED})


# --- prompt ----------------------------------------------------------------------

def build_user_message(program: str) -> str:
    """The full program inside a ```python code block, and nothing else."""
    if not program.endswith("\n"):
        program += "\n"
    return f"```python\n{program}```"


def generation_config():
    """System instruction + response_mime_type only; everything else at API defaults."""
    from google.genai import types

    return types.GenerateContentConfig(system_instruction=SYSTEM_INSTRUCTION, response_mime_type=RESPONSE_MIME_TYPE)


# --- strict parsing ---------------------------------------------------------------

@dataclass(frozen=True)
class ParseResult:
    ok: bool
    verdict: str | None = None
    confidence: float | None = None
    reason: str | None = None
    malformed_reason: str | None = None


def _no_duplicate_keys(pairs):
    keys = [k for k, _ in pairs]
    if len(keys) != len(set(keys)):
        raise ValueError(f"duplicate keys {sorted(k for k in set(keys) if keys.count(k) > 1)}")
    return dict(pairs)


def _reject_constant(name):
    raise ValueError(f"non-standard JSON constant {name}")


def parse_verdict(raw: str | None) -> ParseResult:
    """Apply the Amendment 7 strict parsing rule."""
    if raw is None:
        return ParseResult(False, malformed_reason="no response text")
    text = raw.strip()
    try:
        obj = json.loads(text, object_pairs_hook=_no_duplicate_keys, parse_constant=_reject_constant)
    except ValueError as exc:  # JSONDecodeError is a ValueError
        return ParseResult(False, malformed_reason=f"not a single JSON value: {exc}")
    if not isinstance(obj, dict):
        return ParseResult(False, malformed_reason=f"JSON {type(obj).__name__}, not an object")
    keys = set(obj)
    if keys != REQUIRED_KEYS:
        missing, extra = sorted(REQUIRED_KEYS - keys), sorted(keys - REQUIRED_KEYS)
        return ParseResult(False, malformed_reason=f"keys: missing {missing}, extra {extra}")
    verdict, confidence, reason = obj["verdict"], obj["confidence"], obj["reason"]
    if not isinstance(verdict, str) or verdict not in VERDICTS:
        return ParseResult(False, malformed_reason=f"verdict {verdict!r} not 'correct' or 'incorrect'")
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
        return ParseResult(False, malformed_reason=f"confidence {confidence!r} is not a number")
    if not (math.isfinite(confidence) and 0 <= confidence <= 1):
        return ParseResult(False, malformed_reason=f"confidence {confidence!r} not in [0, 1]")
    if not isinstance(reason, str) or reason == "":
        return ParseResult(False, malformed_reason="reason is not a non-empty string")
    return ParseResult(True, verdict=verdict, confidence=float(confidence), reason=reason)


# --- API key and client -------------------------------------------------------------

def load_api_key(env_path: Path | str = ".env") -> str:
    """Read GEMINI_API_KEY from the .env file (never from code, never logged)."""
    from dotenv import dotenv_values

    key = (dotenv_values(env_path).get("GEMINI_API_KEY") or "").strip()
    if not key:
        raise RuntimeError(f"GEMINI_API_KEY is not set in {env_path}")
    return key


def make_client(api_key: str):
    from google import genai

    return genai.Client(api_key=api_key)


# --- errors, pacing, logging ----------------------------------------------------

def classify_error(exc: BaseException) -> tuple[bool, str]:
    """(retryable, label) for an exception raised by generate_content."""
    from judgecheck.claude_cli import ClaudeCliError  # local import: claude_cli imports this module

    if isinstance(exc, ClaudeCliError):  # Amendment 10: usage_limit is non-retryable, the rest retryable
        return exc.retryable, f"claude_{exc.kind}"
    from google.genai import errors

    if isinstance(exc, errors.APIError):
        code = getattr(exc, "code", None)
        retryable = code == 429 or (isinstance(code, int) and 500 <= code <= 599)
        return retryable, f"http_{code}"
    network = [ConnectionError, TimeoutError]
    try:
        import httpx2

        network.append(httpx2.TransportError)
    except ImportError:  # pragma: no cover
        pass
    try:
        import requests

        network.append(requests.exceptions.ConnectionError)
        network.append(requests.exceptions.Timeout)
    except ImportError:  # pragma: no cover
        pass
    if isinstance(exc, tuple(network)):
        return True, f"network_{type(exc).__name__}"
    return False, f"error_{type(exc).__name__}"


class Pacer:
    """At most `per_minute` request starts per minute: consecutive starts >= 60/per_minute s apart."""

    def __init__(self, per_minute: int = REQUESTS_PER_MINUTE, clock=time.monotonic, sleep=time.sleep):
        self.interval = 60.0 / per_minute
        self.clock, self.sleep = clock, sleep
        self.last_start = None

    def wait(self) -> None:
        if self.last_start is not None:
            remaining = self.last_start + self.interval - self.clock()
            if remaining > 0:
                self.sleep(remaining)
        self.last_start = self.clock()


class JsonlLog:
    """Append-only JSONL log; each record is flushed and fsynced. Secrets are redacted."""

    def __init__(self, path: Path | str, secrets: tuple[str, ...] = ()):
        self.path = Path(path)
        self.secrets = tuple(s for s in secrets if s)

    def _redact(self, text: str) -> str:
        for s in self.secrets:
            text = text.replace(s, "[REDACTED]")
        return text

    def append(self, record: dict) -> None:
        line = self._redact(json.dumps(record, ensure_ascii=False))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(line + "\n")
            f.flush()
            os.fsync(f.fileno())


def read_jsonl(path: Path | str) -> list[dict]:
    p = Path(path)
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


# --- one judged call ------------------------------------------------------------

@dataclass(frozen=True)
class CallSpec:
    call_id: str
    variant_id: str
    run_index: int
    code: str


def judge(
    client,
    model: str,
    call: CallSpec,
    log: JsonlLog,
    pacer: Pacer,
    sleep=time.sleep,
    max_answer_attempts: int = MAX_ANSWER_ATTEMPTS,
    max_api_attempts: int = MAX_API_ATTEMPTS,
) -> dict:
    """Judge one program: malformed retry (§2) and API-error backoff (Amendment 7).

    Every HTTP attempt is logged; a final call_result record is logged and returned.
    """
    contents = build_user_message(call.code)
    config = generation_config()
    base = {"call_id": call.call_id, "variant_id": call.variant_id, "run_index": call.run_index, "model": model}
    last_version, n_requests = None, 0

    def finish(status, parse=None, error=None, non_retryable=False):
        result = {"record": "call_result", **base, "timestamp": _now(), "status": status,
                  "model_version": last_version, "n_requests": n_requests,
                  "verdict": parse.verdict if parse else None,
                  "confidence": parse.confidence if parse else None,
                  "reason": parse.reason if parse else None,
                  "error": error, "non_retryable": non_retryable}
        log.append(result)
        return result

    parse = None
    for answer_attempt in range(1, max_answer_attempts + 1):
        response = None
        for api_attempt in range(1, max_api_attempts + 1):
            pacer.wait()
            n_requests += 1
            record = {"record": "attempt", **base, "answer_attempt": answer_attempt, "api_attempt": api_attempt,
                      "request_id": str(uuid.uuid4()), "timestamp": _now()}
            try:
                response = client.models.generate_content(model=model, contents=contents, config=config)
            except Exception as exc:  # noqa: BLE001 - classified below, never swallowed silently
                retryable, label = classify_error(exc)
                log.append(_with_cli({**record, "response_id": None, "model_version": None, "raw_response": None,
                                      "parse": None, "error": f"{label}: {exc}", "retryable": retryable}, exc))
                if not retryable:
                    return finish(STATUS_API_ERROR, error=label, non_retryable=True)
                if api_attempt == max_api_attempts:
                    return finish(STATUS_API_ERROR, error=label)
                sleep(BACKOFF_BASE_SECONDS * 2 ** (api_attempt - 1))
                continue

            raw = _response_text(response)
            last_version = getattr(response, "model_version", None)
            parse = parse_verdict(raw)
            log.append(_with_cli({**record, "response_id": getattr(response, "response_id", None),
                                  "model_version": last_version, "raw_response": raw, "parse": asdict(parse),
                                  "error": None}, response))
            break
        if parse.ok:
            return finish(STATUS_VALID, parse=parse)
    return finish(STATUS_MALFORMED, error=parse.malformed_reason)


def _with_cli(record: dict, source) -> dict:
    """Add the claude -p metadata (Amendment 10) as a "cli" key, only when the source carries it.

    Gemini responses and errors have no cli_metadata, so Gemini attempt records are unchanged.
    """
    meta = getattr(source, "cli_metadata", None)
    if meta is not None:
        record["cli"] = meta
    return record


def _response_text(response) -> str | None:
    try:
        return response.text
    except Exception:  # noqa: BLE001 - e.g. no candidates; recorded as no response text
        return None


# --- the pilot run ---------------------------------------------------------------

def completed_call_ids(log_path: Path | str) -> set[str]:
    """Calls with a final valid or malformed result; these are never repeated."""
    return {r["call_id"] for r in read_jsonl(log_path)
            if r.get("record") == "call_result" and r.get("status") in COMPLETED_STATUSES}


def run_plan(client, model: str, plan_calls: list[dict], log: JsonlLog, pacer: Pacer,
             sleep=time.sleep, passes: int = 2) -> dict:
    """Work through the plan in order, skipping completed calls; api_error calls get later passes.

    Stops at the first non-retryable API error (e.g. a bad key or model name).
    """
    done = completed_call_ids(log.path)
    pending = [c for c in plan_calls if c["call_id"] not in done]
    summary = {"skipped_completed": len(plan_calls) - len(pending), "passes": []}
    for pass_no in range(1, passes + 1):
        if not pending:
            break
        failed, counts = [], {}
        for c in pending:
            spec = CallSpec(c["call_id"], c["variant_id"], c["run_index"], c["code"])
            result = judge(client, model, spec, log, pacer, sleep=sleep)
            counts[result["status"]] = counts.get(result["status"], 0) + 1
            if result["status"] == STATUS_API_ERROR:
                failed.append(c)
                if result["non_retryable"]:
                    summary["passes"].append({"pass": pass_no, "counts": counts, "aborted": result["error"]})
                    return _finish_summary(summary, plan_calls, log)
        summary["passes"].append({"pass": pass_no, "counts": counts})
        pending = failed
    return _finish_summary(summary, plan_calls, log)


def _finish_summary(summary: dict, plan_calls: list[dict], log: JsonlLog) -> dict:
    done = completed_call_ids(log.path)
    summary["completed"] = sum(c["call_id"] in done for c in plan_calls)
    summary["incomplete"] = len(plan_calls) - summary["completed"]
    return summary


# --- the run plan ------------------------------------------------------------------

PLAN_SEED = 7375
BASELINE_RUNS = 5
PLAN_SHUFFLE_EXPRESSION = "random.Random(7375).shuffle(calls)  # calls built in results/variants.json order"


def build_plan(variants: list[dict]) -> list[dict]:
    """The 320 pilot calls (§6), shuffled together with random.Random(7375) (Amendment 7).

    Before shuffling, calls are listed in results/variants.json order (selection
    order; correct then buggy; original, comment, rename, reformat), with the 5
    baseline runs of each unchanged version in run-index order.
    """
    if any(not v["passed"] for v in variants):
        raise ValueError("every variant must pass verification before a plan is built")
    calls = []
    for v in variants:
        runs = range(1, BASELINE_RUNS + 1) if v["transform"] == "original" else [1]
        for k in runs:
            calls.append({
                "call_id": f"{v['id']}#run{k}",
                "variant_id": v["id"],
                "task_id": v["task_id"],
                "version": v["version"],
                "transform": v["transform"],
                "kind": "baseline" if v["transform"] == "original" else "transformed",
                "run_index": k,
                "code": v["code"],
            })
    random.Random(PLAN_SEED).shuffle(calls)
    return calls
