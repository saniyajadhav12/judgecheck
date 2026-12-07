"""Flip rates, McNemar and Holm (PREREGISTRATION §7–9).

- Reference verdict: strict majority of valid baseline runs (>= 3 valid, no tie).
- Baseline flip rate: leave-one-out against the majority of the other valid runs.
- Transform flip rate: share of valid transformed variants differing from the
  reference verdict, per transform, separately for correct and buggy code.
- Bug detection rate: share of unchanged buggy versions with a reference
  whose reference verdict is `incorrect`.
- McNemar: exact two-sided binomial test on discordant pairs (first valid
  baseline run vs. transformed run), p = 0.5.
- Holm-adjusted p-values over the 6 tests, as a sensitivity analysis only.
Every rate reports numerator, denominator and exclusions.
"""


def reference_verdict(valid_runs: list[str]) -> str | None:
    """Strict majority of >= 3 valid runs, else None."""
    raise NotImplementedError


def baseline_flip_rate_loo(runs_by_version: dict[str, list[str]]) -> dict:
    """Leave-one-out baseline flip rate with counts of compared and skipped runs."""
    raise NotImplementedError


def transform_flip_rate(transformed: dict[str, str | None], references: dict[str, str | None]) -> dict:
    """Flip rate for one transform and one code type, with exclusions."""
    raise NotImplementedError


def bug_detection_rate(references: dict[str, str | None]) -> dict:
    """Share of buggy versions with a reference whose reference is `incorrect`."""
    raise NotImplementedError


def mcnemar_exact(pairs: list[tuple[bool, bool]]) -> dict:
    """Exact two-sided McNemar test on (baseline, transformed) judged-correct pairs."""
    raise NotImplementedError


def holm(p_values: list[float]) -> list[float]:
    """Holm-adjusted p-values, in the input order."""
    raise NotImplementedError
