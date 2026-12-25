"""The backtest on public trial records (M10, ADR-0014), over invented ones.

Written before any outcome was fetched, so that a defect shows here first.
"""

from __future__ import annotations

import csv
import math
import random
import re
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import pytest

from portfolio_agent.forecast import trials as t
from portfolio_agent.forecast import trials_after as after
from portfolio_agent.forecast.backtest import FULL, LATE_SHARE
from portfolio_agent.forecast.report import trials as report
from portfolio_agent.forecast.report import trials_after as after_report

COPIED = date(2023, 10, 30)
ROW = {
    "nct_id": "NCT00000001",
    "study_type": "Interventional",
    "phase": "Phase 2",
    "source_class": "INDUSTRY",
    "source": "Invented Pharma",
    "overall_status": "Recruiting",
    "start_date": "2022-03-31",
    "primary_completion_date": "2025-06-30",
    "primary_completion_date_type": "Anticipated",
    "last_update_posted_date": "2023-05-01",
}


def invented(count: int, *, seed: int = 1, effect: float = 0.35) -> list[t.Trial]:
    """Trials whose delay depends on the sponsor, still open when the copy was made."""
    draw = random.Random(seed)
    slow = [draw.gauss(0.1, effect) for _ in range(max(4, count // 12))]
    made = []
    while len(made) < count:
        sponsor = draw.randrange(len(slow))
        start = COPIED - timedelta(days=draw.randrange(30, 1500))
        planned = draw.randrange(200, 2000)
        end = start + timedelta(days=round(planned * math.exp(slow[sponsor] + draw.gauss(0, 0.2))))
        if start + timedelta(days=planned) <= COPIED or end <= COPIED:
            continue
        finished = end <= date(2026, 12, 1)
        made.append(
            t.Trial(
                f"NCT{len(made):08}",
                sponsor + 1,
                draw.choice(t.PHASES),
                start,
                start + timedelta(days=planned),
                "COMPLETED" if finished else "RECRUITING",
                end,
                finished,
            )
        )
    return made


@pytest.fixture(scope="module")
def result():
    return t.run(invented(240))


def test_a_month_becomes_its_last_day():
    """Covers: M10-REQ-01a"""
    assert t.day("2024-02") == date(2024, 2, 29)
    assert t.day("2024-02-03") == date(2024, 2, 3)
    assert t.day("") is None


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"study_type": "Observational"}, "phase 1 to 3"),
        ({"phase": "Phase 4"}, "phase 1 to 3"),
        ({"source_class": "OTHER"}, "industry"),
        ({"overall_status": "Completed"}, "not open"),
        ({"start_date": "2023-11-30"}, "not started"),
        ({"primary_completion_date_type": "Actual"}, "no anticipated"),
        ({"primary_completion_date": ""}, "no anticipated"),
        ({"primary_completion_date": "2023-10-30"}, "already passed"),
        ({"last_update_posted_date": "2022-10-29"}, "not updated"),
    ],
)
def test_who_is_in_is_decided_from_the_2022_record(change, reason):
    """Covers: M10-REQ-01b, M10-REQ-01c"""
    plans, left_out = t.select([ROW, {**ROW, **change}], COPIED)
    assert len(plans) == 1
    [(said, count)] = left_out.items()
    assert reason in said and count == 1


def test_sponsors_become_numbers(tmp_path):
    """Covers: M10-REQ-01d, ADR-0014"""
    rows = [{**ROW, "nct_id": f"NCT0000000{i}", "source": s} for i, s in enumerate("BAB")]
    plans, _ = t.select(rows, COPIED)
    assert [p.sponsor for p in plans] == [1, 2, 1]
    made = [t.with_outcome(p, {"overallStatus": "RECRUITING"}) for p in plans]
    t.write(made, tmp_path / "x.csv")
    assert t.read(tmp_path / "x.csv") == made


def test_the_plan_is_never_replaced_by_a_later_one():
    """Covers: M10-REQ-01a"""
    [plan], _ = t.select([ROW], COPIED)
    now = {
        "overallStatus": "RECRUITING",
        "startDateStruct": {"date": "2022-05"},
        "primaryCompletionDateStruct": {"date": "2028-01", "type": "ESTIMATED"},
    }
    trial = t.with_outcome(plan, now)
    assert (trial.start, trial.planned_end) == (date(2022, 3, 31), date(2025, 6, 30))
    assert t.outcome(trial) is t.Outcome.RUNNING


@pytest.mark.parametrize(
    ("status", "end", "actual", "stood"),
    [
        ("COMPLETED", date(2025, 1, 1), True, t.Outcome.FINISHED),
        ("ACTIVE_NOT_RECRUITING", date(2026, 9, 1), True, t.Outcome.FINISHED),
        ("COMPLETED", date(2026, 9, 2), True, t.Outcome.RUNNING),
        ("RECRUITING", date(2026, 9, 2), False, t.Outcome.RUNNING),
        ("RECRUITING", date(2026, 9, 1), False, t.Outcome.UNKNOWN),
        ("UNKNOWN", date(2025, 1, 1), False, t.Outcome.UNKNOWN),
        ("TERMINATED", date(2025, 1, 1), True, t.Outcome.TERMINATED),
        ("TERMINATED", None, False, t.Outcome.STOPPED),
        ("WITHDRAWN", date(2025, 1, 1), True, t.Outcome.STOPPED),
        ("COMPLETED", date(2020, 1, 1), True, t.Outcome.UNUSABLE),
        ("", None, False, t.Outcome.UNUSABLE),
    ],
)
def test_how_a_trial_stands(status, end, actual, stood):
    """Covers: M10-REQ-02e"""
    trial = t.Trial("N", 1, "Phase 2", date(2022, 1, 1), date(2025, 1, 1), status, end, actual)
    assert t.outcome(trial) is stood


def test_nothing_after_the_cutoff_is_used():
    """Covers: M10-REQ-01a, M10-REQ-02b"""
    made = [t.milestone(x, t.outcome(x)) for x in invented(120)]
    cutoff = date(2025, 1, 1)
    changed = [
        replace(m, actual_end=m.actual_end + timedelta(days=90))
        if m.actual_end and m.actual_end > cutoff
        else m
        for m in made
    ]
    first, second = (t.forecasts_at(x, cutoff)[0] for x in (made, changed))
    assert [(f.predicted, f.late_chance) for f in first] == [
        (f.predicted, f.late_chance) for f in second
    ]


def test_the_usual_delay_is_the_median_of_what_had_finished():
    """Covers: M10-REQ-02c"""
    made = [t.milestone(x, t.outcome(x)) for x in invented(120)]
    cutoff = date(2025, 7, 1)
    late = sorted(
        (m.actual_end - m.planned_end).days for m in made if m.actual_end and m.actual_end <= cutoff
    )
    middle = len(late) // 2
    usual = round((late[middle] + late[~middle]) / 2)
    found = [f for f in t.forecasts_at(made, cutoff)[0] if f.method == t.USUAL_DELAY]
    assert found
    for f in found:
        due = f.milestone.planned_end + timedelta(days=usual)
        assert f.predicted == max(due, cutoff + timedelta(days=1))


def test_a_sponsor_that_is_always_slow_is_learned(result):
    """The delays here depend on the sponsor, so the model has to win. Covers: M10-REQ-02c"""
    assert [d.other for d in result.differences] == [t.PLAN, t.USUAL_DELAY, t.USUAL_OVERRUN]
    assert all(d.verdict == "the model is better" for d in result.differences)
    assert 0.35 < result.scores[FULL].in_range < 0.65


def test_unknown_trials_are_counted_apart_and_then_as_late(result):
    """Covers: M10-REQ-02e"""
    made = invented(240)
    # Three that finished near the end say nothing instead.
    silent = {x.number for x in made if x.end_is_actual and x.end > date(2026, 5, 1)}
    silent = set(sorted(silent)[:3])
    changed = [
        replace(x, end_is_actual=False, end=date(2026, 8, 1), status="UNKNOWN")
        if x.number in silent
        else x
        for x in made
    ]
    other = t.run(changed)
    assert other.stood[t.Outcome.UNKNOWN] == 3
    assert other.forecasts[t.Outcome.UNKNOWN] > 0
    assert other.lateness_scored < other.if_late_scored <= other.lateness_scored + 27
    assert other.if_late[FULL][0] != other.scores[FULL].late_score
    # With none unknown the two ways agree.
    assert result.if_late[FULL][0] == pytest.approx(result.scores[FULL].late_score)
    assert result.if_late[LATE_SHARE][0] == pytest.approx(result.scores[LATE_SHARE].late_score)
    assert result.lateness_scored == result.if_late_scored


def test_terminated_trials_are_left_out_or_counted_as_finished():
    """Covers: M10-REQ-01c"""
    made = [
        replace(x, status="TERMINATED") if i % 20 == 0 and x.end_is_actual else x
        for i, x in enumerate(invented(240))
    ]
    without, counted = t.run(made), t.run(made, terminated_as_finished=True)
    assert without.stood == counted.stood
    assert without.stood[t.Outcome.TERMINATED] > 0
    assert without.forecasts[t.Outcome.TERMINATED] == 0 < counted.forecasts[t.Outcome.TERMINATED]
    text = report(without, counted)
    assert t.PLAN in text and "counted as finished" in text


def test_the_run_gives_the_same_result_twice(result):
    """Covers: M10-REQ-03c"""
    assert t.run(invented(240)) == result


def test_the_later_checks_score_the_same_forecasts_as_the_result(result):
    """Covers: M10-REQ-04a, M10-REQ-04b"""
    checks = after.check(invented(240))
    assert checks.lateness_scored == result.lateness_scored
    assert checks.model_ranking == pytest.approx(result.scores[FULL].ranking)
    assert checks.low <= checks.model_ranking - checks.days_left_ranking <= checks.high
    assert sum(c.scored for c in checks.cutoffs) == result.forecasts[t.Outcome.FINISHED]
    for method, name in ((t.PLAN, "plan_error"), (FULL, "model_error")):
        total = sum(getattr(c, name) * c.scored for c in checks.cutoffs if c.scored)
        average = total / sum(c.scored for c in checks.cutoffs)
        assert average == pytest.approx(result.scores[method].mean_error_days)
    assert "days left until the planned date" in after_report(checks)


def test_a_trial_still_running_counts_as_not_finished_by_its_date():
    """Covers: M10-REQ-04c"""
    made = invented(240)
    ended = t.Trial(
        "NCT99999999", 1, "Phase 2", date(2022, 1, 1), date(2026, 7, 1),
        "COMPLETED", date(2026, 6, 1), True,
    )  # fmt: skip
    running = replace(ended, status="RECRUITING", end=date(2027, 6, 1), end_is_actual=False)
    before = after.check([*made, ended]).finished[t.PLAN]
    now = after.check([*made, running]).finished[t.PLAN]
    assert now.dates == before.dates
    assert round((before.share - now.share) * now.dates) == len(t.CUTOFFS)


def test_two_equal_rankings_have_no_difference():
    """Covers: M10-REQ-04a"""
    draw = random.Random(3)
    same = [(f"S{i % 9}", c := draw.random(), c, draw.random() < c) for i in range(200)]
    assert after.ranking_interval(same) == (0, 0)
    better = [(s, float(late), c, late) for s, _, c, late in same]
    assert after.ranking_interval(better)[0] > 0


REPOSITORY = Path(__file__).resolve().parent.parent
EXTRACTS = [
    REPOSITORY / "evaluation" / folder / "trials.csv"
    for folder in ("trials", "trials-other-sponsors")
]


@pytest.mark.parametrize("extract", EXTRACTS, ids=lambda p: p.parent.name)
def test_the_extract_has_only_the_allowed_columns_and_no_names(extract):
    """Covers: M10-REQ-01d, M11-REQ-01b, ADR-0014, ADR-0015"""
    with extract.open(encoding="utf-8", newline="") as file:
        rows = list(csv.reader(file))
    assert rows[0] == [
        "number", "sponsor", "phase", "start", "planned_end", "status", "end", "end_is_actual",
    ]  # fmt: skip
    a_date = r"\d{4}-\d\d-\d\d"
    allowed = [
        r"NCT\d{8}", r"\d+", "|".join(t.PHASES), a_date, a_date, "[A-Z_]*", f"({a_date})?", "[01]",
    ]  # fmt: skip
    for row in rows[1:]:
        assert len(row) == len(allowed)
        assert all(re.fullmatch(a, value) for a, value in zip(allowed, row, strict=True)), row


@pytest.mark.parametrize("extract", EXTRACTS, ids=lambda p: p.parent.name)
def test_the_description_credits_its_sources_and_says_it_is_frozen(extract):
    """Covers: M10-REQ-01d, M11-REQ-01b, ADR-0014, ADR-0015"""
    text = (extract.parent / "README.md").read_text(encoding="utf-8")
    for needed in (
        "National Library of Medicine",
        "Clinical Trials Transformation Initiative",
        "10.5281/zenodo.10058991",
        "CC BY 4.0",
        "frozen copy",
        "not kept current",
        "What was changed",
    ):
        assert needed in text
    assert f"{len(t.read(extract))} clinical trials" in text


def test_no_trial_is_in_both_extracts():
    """Covers: M11-REQ-01b, ADR-0015"""
    first, second = ({x.number for x in t.read(path)} for path in EXTRACTS)
    assert not first & second


def test_only_the_backtests_read_the_extracts():
    """Covers: ADR-0014, ADR-0015"""
    naming = {
        path.relative_to(REPOSITORY).as_posix()
        for folder in ("src", "scripts")
        for path in (REPOSITORY / folder).rglob("*.py")
        if "trials.csv" in path.read_text(encoding="utf-8")
    }
    assert naming == {
        "scripts/backtest_trials.py",
        "scripts/backtest_fresh_trials.py",
        "scripts/fetch_trials.py",
    }
    importing = {
        path.relative_to(REPOSITORY).as_posix()
        for path in (REPOSITORY / "src").rglob("*.py")
        if "forecast.trials import" in path.read_text(encoding="utf-8")
    }
    assert importing == {
        "src/portfolio_agent/forecast/fresh_trials.py",
        "src/portfolio_agent/forecast/report.py",
        "src/portfolio_agent/forecast/trials_after.py",
    }
