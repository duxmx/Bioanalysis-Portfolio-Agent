"""Backtest results as the tables ``docs/forecasting.md`` records."""

from __future__ import annotations

from collections.abc import Sequence
from statistics import mean

from portfolio_agent.forecast.backtest import FIRST, FULL, LATE_SHARE, METHODS, PLAN, Backtest

# (heading, field, format)
_COLUMNS = (
    ("Error, days", "mean_error_days", ".2f"),
    ("Bias, days", "mean_bias_days", "+.2f"),
    ("Error with unfinished, at least", "least_error_days", ".2f"),
    ("In range", "in_range", ".2f"),
    ("Late score", "late_score", ".3f"),
    ("Ranking", "ranking", ".2f"),
)


def _average(results: Sequence[Backtest], method: str, field: str) -> float | None:
    found = [getattr(s, field) for r in results for s in r.scores if s.method == method]
    values = [v for v in found if v is not None]
    return mean(values) if values else None


def _table(results: Sequence[Backtest]) -> list[str]:
    lines = [
        "| Method | " + " | ".join(heading for heading, _, _ in _COLUMNS) + " |",
        "|---" * (len(_COLUMNS) + 1) + "|",
    ]
    for method in METHODS:
        cells = []
        for _, field, form in _COLUMNS:
            value = _average(results, method, field)
            cells.append("" if value is None else format(value, form))
        lines.append(f"| {method} | " + " | ".join(cells) + " |")
    return lines


def one_portfolio(result: Backtest) -> str:
    counts = (
        f"{result.forecasts} forecasts at {len(result.cutoffs)} monthly cutoffs,"
        f" {result.cutoffs[0]} to {result.cutoffs[-1]}. {result.unfinished} are of milestones"
        f" still unfinished, and {result.not_yet_due} are scored on lateness."
        f" {result.stalled} more were left out as stalled, of which"
        f" {result.stalled_finished} finished later."
    )
    return "\n".join([counts, "", *_table([result])])


def _wins(results: Sequence[Backtest], field: str, other: str) -> int:
    """In how many portfolios the model's error was the lower of the two."""
    wins = 0
    for result in results:
        by_method = {s.method: getattr(s, field) for s in result.scores}
        wins += by_method[FULL] < by_method[other]
    return wins


def many_portfolios(seeds: range, study_count: int, results: Sequence[Backtest]) -> str:
    n = len(results)

    def total(field: str) -> int:
        return sum(getattr(r, field) for r in results)

    counts = (
        f"Seeds {seeds[0]} to {seeds[-1]}, {study_count} studies each: the average of"
        f" {n} portfolios. {total('forecasts')} forecasts in all, {total('not_yet_due')} scored on"
        f" lateness. {total('stalled')} more were left out as stalled, of which"
        f" {total('stalled_finished')} finished later."
    )
    wins = (
        f"The model's date error was lower than the plan's in {_wins(results, 'mean_error_days', PLAN)}"
        f" of {n} portfolios, and lower than the first model's in"
        f" {_wins(results, 'mean_error_days', FIRST)}. Its late score was lower than the share late"
        f" so far in {_wins(results, 'late_score', LATE_SHARE)}, and lower than the first model's"
        f" in {_wins(results, 'late_score', FIRST)}."
    )
    return "\n".join([counts, "", *_table(results), "", wins])
