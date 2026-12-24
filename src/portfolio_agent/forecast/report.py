"""Backtest results as the tables ``docs/forecasting.md`` records."""

from __future__ import annotations

from collections.abc import Sequence
from statistics import mean

from portfolio_agent.forecast.backtest import FIRST, FULL, LATE_SHARE, METHODS, PLAN, Backtest
from portfolio_agent.forecast.fresh_trials import Gain
from portfolio_agent.forecast.fresh_trials import Result as FreshResult
from portfolio_agent.forecast.trials import CUTOFFS, OUTCOMES_TO, Outcome, Result
from portfolio_agent.forecast.trials import METHODS as TRIAL_METHODS
from portfolio_agent.forecast.trials_after import Checks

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


def trials(result: Result, other_way: Result) -> str:
    """The backtest on public trial records. ``other_way`` counts terminated trials too."""
    count, made = result.stood, result.forecasts
    left_out = count[Outcome.TERMINATED] + count[Outcome.STOPPED]
    lines = [
        (
            f"{sum(count.values())} trials were selected. By {OUTCOMES_TO}, {count[Outcome.FINISHED]}"
            f" had finished, {count[Outcome.RUNNING]} were still running and"
            f" {count[Outcome.UNKNOWN]} were unknown. {left_out} had been stopped early and"
            f" {count[Outcome.UNUSABLE]} had no usable date, and are left out. The rest have"
            f" {result.sponsors} sponsors."
        ),
        "",
        (
            f"{sum(made.values())} forecasts at {len(CUTOFFS)} quarterly cutoffs, {CUTOFFS[0]} to"
            f" {CUTOFFS[-1]}: {made[Outcome.FINISHED]} for trials that have since finished,"
            f" {made[Outcome.RUNNING]} for trials still running and {made[Outcome.UNKNOWN]} for"
            f" unknown ones. {result.stalled} more were left out as stalled."
            f" {result.finished_by_first} trials had finished by the first cutoff."
        ),
        "",
        "| Method | Mean error, days | Median error | Bias | Error with those still running, at least |",
        "|---|---|---|---|---|",
    ]
    for name in TRIAL_METHODS:
        s = result.scores[name]
        lines.append(
            f"| {name} | {s.mean_error_days:.0f} | {result.median_errors[name]:.0f}"
            f" | {s.mean_bias_days:+.0f} | {s.least_error_days:.0f} |"
        )
    lines += [
        "",
        "| The model against | Difference in mean error, days | 95% interval | Result |",
        "|---|---|---|---|",
    ]
    lines += [
        f"| {d.other} | {d.days:+.1f} | {d.low:+.1f} to {d.high:+.1f} | {d.verdict} |"
        for d in result.differences
    ]
    lines += [
        "",
        "| Chance of being late | Forecasts | Score, share late so far | Score, model | Ranking, model |",
        "|---|---|---|---|---|",
    ]
    full, share = result.scores[FULL], result.scores[LATE_SHARE]
    lines.append(
        f"| without the unknown trials | {result.lateness_scored} | {share.late_score:.3f}"
        f" | {full.late_score:.3f} | {full.ranking:.2f} |"
    )
    late_full, late_share = result.if_late[FULL], result.if_late[LATE_SHARE]
    lines.append(
        f"| with them counted as late | {result.if_late_scored} | {late_share[0]:.3f}"
        f" | {late_full[0]:.3f} | {late_full[1]:.2f} |"
    )
    against = "; ".join(
        f"{d.days:+.1f} ({d.low:+.1f} to {d.high:+.1f}) against {d.other}"
        for d in other_way.differences
    )
    lines += [
        "",
        f"The model's range held {full.in_range:.0%} of the outcomes. It should hold about half.",
        "",
        (
            f"With the {count[Outcome.TERMINATED]} terminated trials counted as finished, the"
            f" differences are {against}."
        ),
    ]
    return "\n".join(lines)


def trials_after(checks: Checks) -> str:
    """The checks made after the result on public trial records was known."""

    def days(error: float | None) -> str:
        return "" if error is None else f"{error:.0f}"

    lines = [
        "| Ranking of late trials above ones on time | AUC |",
        "|---|---|",
        f"| model | {checks.model_ranking:.3f} |",
        f"| days left until the planned date | {checks.days_left_ranking:.3f} |",
        "",
        (
            f"The model less the rule: {checks.model_ranking - checks.days_left_ranking:+.3f}, 95%"
            f" interval {checks.low:+.3f} to {checks.high:+.3f}, over {checks.lateness_scored}"
            " forecasts."
        ),
        "",
        "| Cutoff | Forecasts | Share scored | Error of the plan, days | Error of the model, days |",
        "|---|---|---|---|---|",
    ]
    lines += [
        f"| {c.on} | {c.forecasts} | {c.scored / c.forecasts:.0%} | {days(c.plan_error)}"
        f" | {days(c.model_error)} |"
        for c in checks.cutoffs
    ]
    lines += [
        "",
        "| Method | Dates given | Trials finished by then | With unknown trials as not finished |",
        "|---|---|---|---|",
    ]
    lines += [
        f"| {name} | {f.dates} | {f.share:.0%} | {f.share_with_unknown:.0%}"
        f" of {f.dates_with_unknown} |"
        for name, f in checks.finished.items()
    ]
    return "\n".join(lines)


def _gain(gain: Gain, form: str) -> str:
    return (
        f"| {gain.method} | {gain.other} | {gain.value:{form}}"
        f" | {gain.low:{form}} to {gain.high:{form}} | {gain.verdict} |"
    )


def fresh_trials(result: FreshResult) -> str:
    """The test of M11, on trials nobody had looked at."""
    count, known, everything = result.stood, result.known, result.everything
    left_out = count[Outcome.TERMINATED] + count[Outcome.STOPPED]
    lines = [
        (
            f"{sum(count.values())} trials were selected. By {OUTCOMES_TO}, {count[Outcome.FINISHED]}"
            f" had finished, {count[Outcome.RUNNING]} were still running and"
            f" {count[Outcome.UNKNOWN]} were unknown. {left_out} had been stopped early and"
            f" {count[Outcome.UNUSABLE]} had no usable date, and are left out. The rest have"
            f" {result.sponsors} sponsors. {known.forecasts} forecasts, or {everything.forecasts}"
            " with those of unknown trials."
        ),
        "",
        (
            "| Dates | Error, unfinished trials included | With unknown trials as open"
            " | Finished trials only |"
        ),
        "|---|---|---|---|",
    ]
    lines += [
        f"| {n} | {known.errors[n]:.0f} | {everything.errors[n]:.0f}"
        f" | {result.finished_errors[n]:.0f} |"
        for n in known.errors
    ]
    lines += [
        "",
        "| Dates of | Against | Difference in days | 95% interval | Result |",
        "|---|---|---|---|---|",
        *(_gain(g, "+.1f") for g in known.date_gains),
        "",
        "| Chance of being late | Ranking | With unknown trials as open | Squared error |",
        "|---|---|---|---|",
    ]
    for n, value in known.rankings.items():
        squared = f"{known.squared[n]:.3f}" if n in known.squared else ""
        lines.append(f"| {n} | {value:.3f} | {everything.rankings[n]:.3f} | {squared} |")
    lines += [
        "",
        "| Ranking of | Against | Difference | 95% interval | Result |",
        "|---|---|---|---|---|",
        *(_gain(g, "+.3f") for g in known.ranking_gains),
        "",
        f"Lateness is scored on {known.lateness_scored} forecasts, {known.share_late:.0%} of them"
        " late. With unknown trials as open, the differences in the order above are "
        + "; ".join(
            [f"{g.value:+.1f} ({g.low:+.1f} to {g.high:+.1f}) days" for g in everything.date_gains]
            + [f"{g.value:+.3f} ({g.low:+.3f} to {g.high:+.3f})" for g in everything.ranking_gains]
        )
        + ".",
    ]
    return "\n".join(lines)


def against_never(result: FreshResult) -> str:
    """Checked after the result of M11 was known."""
    never = result.never
    lines = [
        (
            f'Always answering "not before {OUTCOMES_TO}" is wrong by {never.error:.0f} days.'
            f" {never.finished:.0%} of the forecasts are of trials that had finished by then."
        ),
        "",
        "| Dates of | Against | Difference in days | 95% interval | Result |",
        "|---|---|---|---|---|",
        *(_gain(g, "+.1f") for g in never.gains),
    ]
    return "\n".join(lines)


def against_days_left(pairs: Sequence[tuple[float, float]]) -> str:
    """The product's model and the days left, ranking late work on generated portfolios."""
    model, days_left = (mean(side) for side in zip(*pairs, strict=True))
    wins = sum(a > b for a, b in pairs)
    return (
        f"Over {len(pairs)} generated portfolios, the product's model ranked late work at"
        f" {model:.2f} on average, and the days left at {days_left:.2f}. The model ranked"
        f" better in {wins}."
    )
