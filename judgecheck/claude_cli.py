"""Claude judge backend through `claude -p` (PREREGISTRATION Amendment 10).

ClaudeCliClient mimics the part of the google-genai client that judge.judge()
uses: client.models.generate_content(model=..., contents=..., config=...)
returning an object with .text, .model_version and .response_id. So the
prompt, the strict parser, the malformed retry (§2), the API-error backoff and
the pacing (Amendment 7) are shared unchanged with the Gemini path.

Each call runs, with the user message on stdin:
    claude -p --system-prompt <SYSTEM_INSTRUCTION> --tools "" --safe-mode
           --no-session-persistence --model <model> --output-format json
in a newly created, empty temporary directory, with a timeout.

- .text          = the JSON output's "result" field
- .model_version = the model name(s) from "modelUsage"
- .response_id   = "session_id"
- .cli_metadata  = duration, stop reason, error flag, usage and model, logged
                   with the attempt; "credential_expires_at" is dropped.

Failures raise ClaudeCliError; judge.classify_error labels them. A usage-limit
error is non-retryable, so run_plan stops and the run resumes later.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from types import SimpleNamespace

from judgecheck.judge import SYSTEM_INSTRUCTION

ALLOWED_MODEL = "sonnet"  # Amendment 10: --model sonnet
CLI_TIMEOUT_SECONDS = 300
DROPPED_KEYS = frozenset({"credential_expires_at"})
STDERR_LOG_CHARS = 2000

# Kept from the CLI's JSON output in each attempt record (Amendment 10).
METADATA_KEYS = ("duration_ms", "duration_api_ms", "stop_reason", "is_error", "subtype", "usage", "modelUsage")

# Usage-limit detection: case-insensitive substrings of the CLI's error text.
# This is a heuristic; the real limit message was not seen before the pilot, so
# every is_error response logs its full "result" text for later checking.
USAGE_LIMIT_PHRASES = ("usage limit", "hit your limit", "limit reached", "limit will reset")

# Error kinds. All are retryable with backoff except usage_limit.
KIND_EXIT_CODE = "exit_code"
KIND_IS_ERROR = "is_error"
KIND_INVALID_JSON = "invalid_json"
KIND_TIMEOUT = "timeout"
KIND_USAGE_LIMIT = "usage_limit"
RETRYABLE_KINDS = frozenset({KIND_EXIT_CODE, KIND_IS_ERROR, KIND_INVALID_JSON, KIND_TIMEOUT})


class ClaudeCliError(Exception):
    """A `claude -p` call that did not produce a model answer."""

    def __init__(self, kind: str, message: str, cli_metadata: dict | None = None):
        super().__init__(message)
        self.kind = kind
        self.cli_metadata = cli_metadata

    @property
    def retryable(self) -> bool:
        return self.kind in RETRYABLE_KINDS


class ApiKeySetError(RuntimeError):
    pass


def refuse_if_api_key(environ=None) -> None:
    """Amendment 10: authentication is the Northeastern login; never an API key."""
    env = os.environ if environ is None else environ
    if env.get("ANTHROPIC_API_KEY"):
        raise ApiKeySetError("ANTHROPIC_API_KEY is set; refusing to start (Amendment 10: no API key). "
                             "Unset it and use the logged-in claude CLI.")


def build_command(model: str) -> list[str]:
    return ["claude", "-p", "--system-prompt", SYSTEM_INSTRUCTION, "--tools", "", "--safe-mode",
            "--no-session-persistence", "--model", model, "--output-format", "json"]


def drop_keys(obj, keys=DROPPED_KEYS):
    """A copy of obj with every dict key in `keys` removed, at any depth."""
    if isinstance(obj, dict):
        return {k: drop_keys(v, keys) for k, v in obj.items() if k not in keys}
    if isinstance(obj, list):
        return [drop_keys(v, keys) for v in obj]
    return obj


def model_from_usage(model_usage) -> str | None:
    """The model name from "modelUsage" (sorted and comma-joined if there are several)."""
    if not isinstance(model_usage, dict) or not model_usage:
        return None
    return ",".join(sorted(model_usage))


def is_usage_limit(text: str | None) -> bool:
    t = (text or "").lower()
    return any(p in t for p in USAGE_LIMIT_PHRASES)


def _metadata(out: dict, returncode: int) -> dict:
    meta = {k: out.get(k) for k in METADATA_KEYS if k in out}
    meta["model"] = model_from_usage(out.get("modelUsage"))
    meta["exit_code"] = returncode
    return drop_keys(meta)


def parse_cli_output(stdout: str, stderr: str, returncode: int):
    """Turn one CLI run into a response object, or raise ClaudeCliError."""
    try:
        out = json.loads(stdout)
    except ValueError:
        out = None
    if not isinstance(out, dict):
        meta = {"exit_code": returncode, "stdout": (stdout or "")[:STDERR_LOG_CHARS],
                "stderr": (stderr or "")[:STDERR_LOG_CHARS]}
        if is_usage_limit(stdout) or is_usage_limit(stderr):
            raise ClaudeCliError(KIND_USAGE_LIMIT, f"usage limit (exit code {returncode})", meta)
        if returncode != 0:
            raise ClaudeCliError(KIND_EXIT_CODE, f"exit code {returncode}, output is not JSON", meta)
        raise ClaudeCliError(KIND_INVALID_JSON, "CLI output is not a JSON object", meta)

    meta = _metadata(out, returncode)
    result = out.get("result")
    if out.get("is_error") or returncode != 0:
        meta["result"] = result  # full text of any error response, so the real message is recorded
        if stderr:
            meta["stderr"] = stderr[:STDERR_LOG_CHARS]
        text = result if isinstance(result, str) else ""
        if is_usage_limit(text):
            raise ClaudeCliError(KIND_USAGE_LIMIT, f"usage limit: {text[:200]}", meta)
        if out.get("is_error"):
            raise ClaudeCliError(KIND_IS_ERROR, f"is_error: {text[:200]}", meta)
        raise ClaudeCliError(KIND_EXIT_CODE, f"exit code {returncode}", meta)

    return SimpleNamespace(text=result if isinstance(result, str) else None,
                           model_version=meta["model"], response_id=out.get("session_id"),
                           cli_metadata=meta)


class _Models:
    def __init__(self, timeout: float, run):
        self.timeout, self._run = timeout, run

    def generate_content(self, model, contents, config=None):
        """`config` (the Gemini generation config) is ignored: the CLI gets only the Amendment 10 flags."""
        if model != ALLOWED_MODEL:
            raise ValueError(f"Amendment 10 fixes --model {ALLOWED_MODEL}; got {model!r}")
        refuse_if_api_key()
        with tempfile.TemporaryDirectory(prefix="judgecheck-claude-") as cwd:
            try:
                proc = self._run(build_command(model), input=contents, cwd=cwd, capture_output=True,
                                 text=True, timeout=self.timeout, check=False)
            except subprocess.TimeoutExpired as exc:
                raise ClaudeCliError(KIND_TIMEOUT, f"timed out after {self.timeout} s",
                                     {"timeout_seconds": self.timeout}) from exc
        return parse_cli_output(proc.stdout, proc.stderr, proc.returncode)


class ClaudeCliClient:
    def __init__(self, timeout: float = CLI_TIMEOUT_SECONDS, run=None):
        refuse_if_api_key()
        # Looked up at call time so tests can patch subprocess.run.
        self.models = _Models(timeout, run or (lambda *a, **kw: subprocess.run(*a, **kw)))
