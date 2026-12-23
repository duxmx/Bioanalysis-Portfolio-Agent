"""The backtest as the table ``docs/forecasting.md`` records."""

from __future__ import annotations

from portfolio_agent.forecast.backtest import Backtest


def as_markdown(result: Backtest) -> str:
    def cell(value: float | None) -> str:
        return "" if value is None else str(value)

    lines = [
        (
            f"{result.forecasts} forecasts of {result.milestones} milestones at"
            f" {len(result.cutoffs)} monthly cutoffs, {result.cutoffs[0]} to {result.cutoffs[-1]}."
            f" For {result.unfinished} of the forecasts, the milestone is still unfinished."
        ),
        "",
        (
            "| Method | Mean error, days | Mean bias, days | Error with unfinished, at least"
            " | In range | Late score |"
        ),
        "|---|---|---|---|---|---|",
    ]
    lines += [
        f"| {s.method} | {s.mean_error_days} | {s.mean_bias_days:+} | {s.least_error_days}"
        f" | {cell(s.in_range)} | {cell(s.late_score)} |"
        for s in result.scores
    ]
    lines.append(f"| share late so far | | | | | {result.base_late_score} |")
    return "\n".join(lines)
