"""Gemini judge client and strict JSON contract (PREREGISTRATION §2).

- Model: Gemini 3.5 Flash Lite, free tier, API-default temperature. The
  model identifier reported by the API is logged with every call.
- Output contract: {"verdict": "correct" | "incorrect", "confidence": 0-1,
  "reason": string}.
- One retry on a malformed response; both attempts are logged. Still
  malformed after the retry = invalid run.
- GEMINI_API_KEY is read from .env (gitignored), never hard-coded.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Verdict:
    """A parsed, contract-valid judge response."""

    verdict: str
    confidence: float
    reason: str


class MalformedResponse(ValueError):
    """Raised when a response violates the JSON contract."""


def load_api_key() -> str:
    """Read GEMINI_API_KEY from .env / the environment."""
    raise NotImplementedError


def build_prompt(code: str, problem: dict) -> str:
    """Return the judge prompt for one program."""
    raise NotImplementedError


def parse_verdict(raw: str) -> Verdict:
    """Parse and validate a raw response; raise MalformedResponse if invalid."""
    raise NotImplementedError


def judge(code: str, problem: dict, client) -> dict:
    """Call the model (one retry on malformed output) and return a log record."""
    raise NotImplementedError
