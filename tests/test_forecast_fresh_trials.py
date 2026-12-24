"""The finish-rate method and the test of M11, over invented trials."""

from __future__ import annotations

import random
from dataclasses import replace
from datetime import date, timedelta

import pytest
from test_forecast_trials import COPIED, ROW, invented

from portfolio_agent.forecast import fresh_trials as f
from portfolio_agent.forecast import trials as t
from portfolio_agent.forecast.backtest import FULL
from portfolio_agent.forecast.finish_rate import Work, learn
from portfolio_agent.forecast.report import fresh_trials as report

SEEN = date(2022, 1, 1)
ON = date(2024, 1, 1)


def steady(count: int, daily: float, sponsor: str, seed: int) -> list[Work]:
    """Work that finishes at the same rate every day, whatever its plan says."""
    draw = random.Random(seed)
    made = []
    for _ in range(count):
        end = SEEN + timedelta(days=1 + int(draw.expovariate(daily)))
        planned = SEEN + timedelta(days=draw.randrange(30, 700))
        made.append(Work(sponsor, "Phase 2", planned, end if end <= ON else None))
    return made


def test_a_known_rate_is_found():
    """At 1 in 300 a day, half finish in 208 days. Covers: M11-REQ-02b"""
    rate = learn(steady(4000, 1 / 300, "a", 1), seen_from=SEEN, on=ON)
    work = Work("a", "Phase 2", ON + timedelta(days=100), None)
    assert (rate.middle(work, ON) - ON).days == pytest.approx(208, rel=0.15)
    assert rate.late_chance(work, ON) == pytest.approx(0.717, abs=0.05)


def test_a_slow_sponsor_is_likelier_to_be_late():
    """Covers: M11-REQ-02b"""
    history = steady(400, 1 / 200, "quick", 1) + steady(400, 1 / 900, "slow", 2)
    rate = learn(history, seen_from=SEEN, on=ON)
    planned = ON + timedelta(days=100)
    quick, slow, new = (Work(s, "Phase 2", planned, None) for s in ("quick", "slow", "new"))
    assert rate.late_chance(quick, ON) < rate.late_chance(new, ON) < rate.late_chance(slow, ON)
    assert rate.middle(quick, ON) < rate.middle(slow, ON)


def test_work_found_to_have_ended_before_it_was_seen_teaches_nothing():
    """It once gave a sponsor a negative multiplier, and chances above 1. Covers: M11-REQ-01c"""
    history = steady(500, 1 / 300, "a", 1)
    early = [
        Work("b", "Phase 2", SEEN + timedelta(days=60), SEEN - timedelta(days=d))
        for d in range(100, 400)
    ]
    with_them = learn([*history, *early], seen_from=SEEN, on=ON)
    assert with_them == learn(history, seen_from=SEEN, on=ON)
    work = Work("b", "Phase 2", ON + timedelta(days=100), None)
    assert 0 <= with_them.late_chance(work, ON) <= 1


def test_a_date_is_never_in_the_past():
    """Covers: M11-REQ-02a"""
    rate = learn(steady(500, 1 / 100, "a", 1), seen_from=SEEN, on=ON)
    assert rate.middle(Work("a", None, SEEN, None), ON) > ON
    assert rate.late_chance(Work("a", None, SEEN, None), ON) == 1


def test_an_unfinished_trial_counts_in_the_error():
    """Covers: M11-REQ-02a"""
    end = f.OUTCOMES_TO
    assert f.error(end - timedelta(days=50), None) == 50
    assert f.error(end + timedelta(days=50), None) == 0
    assert f.error(end + timedelta(days=50), end - timedelta(days=10)) == 10


def test_nothing_after_the_cutoff_is_used():
    """Covers: M11-REQ-01a"""
    made = invented(150)
    stood = {x.number: t.outcome(x) for x in made}
    milestones = [t.milestone(x, stood[x.number]) for x in made]
    cutoff = date(2025, 1, 1)
    changed = [
        replace(m, actual_end=m.actual_end + timedelta(days=90))
        if m.actual_end and m.actual_end > cutoff
        else m
        for m in milestones
    ]
    first, second = (f.guesses_at(x, stood, cutoff) for x in (milestones, changed))
    assert first
    assert [(g.dates, g.chances) for g in first] == [(g.dates, g.chances) for g in second]


@pytest.mark.parametrize(
    ("low", "high", "lower_is_better", "said"),
    [
        (-9, -1, True, "better"),
        (1, 9, True, "worse"),
        (1, 9, False, "better"),
        (-9, -1, False, "worse"),
        (-1, 9, True, "not told apart"),
        (0, 9, False, "not told apart"),
    ],
)
def test_a_method_wins_only_if_the_whole_interval_does(low, high, lower_is_better, said):
    """Covers: M11-REQ-02a, M11-REQ-02b"""
    assert f.Gain("a", "b", 0, low, high, lower_is_better).verdict == said


def test_the_whole_test_runs_and_agrees_with_m10():
    """Covers: M11-REQ-02a, M11-REQ-03a"""
    made = invented(240)
    result, before = f.run(made), t.run(made)
    assert result.stood == before.stood
    assert result.known.lateness_scored == before.lateness_scored
    assert result.known.rankings[FULL] == pytest.approx(before.scores[FULL].ranking)
    assert result.finished_errors[FULL] == pytest.approx(before.scores[FULL].mean_error_days)
    assert result.known == result.everything  # None is unknown here.
    assert f.PLUS_A_YEAR in report(result)


def test_saying_never_is_wrong_only_about_what_finished():
    """Covers: M11-REQ-03a"""
    made = invented(120)
    stood = {x.number: t.outcome(x) for x in made}
    milestones = [t.milestone(x, stood[x.number]) for x in made]
    guesses = f.guesses_at(milestones, stood, t.CUTOFFS[0])
    never = f.against_never(guesses)
    ended = [g.milestone.actual_end for g in guesses if g.milestone.actual_end]
    assert never.error == sum((f.OUTCOMES_TO - e).days for e in ended) / len(guesses)
    assert never.finished == len(ended) / len(guesses)


def test_the_second_set_has_no_sponsor_of_the_first():
    """Covers: M11-REQ-01b"""
    other = {**ROW, "source_class": "OTHER"}
    industry, _ = t.select([ROW, other], COPIED)
    others, left_out = t.select([ROW, other, {**other, "phase": "Phase 4"}], COPIED, industry=False)
    assert len(industry) == len(others) == 1
    assert left_out["sponsor classed as industry"] == 1


def test_the_product_model_and_the_days_left_can_be_compared():
    """Covers: M11-REQ-02c"""
    model, days_left = f.portfolio_rankings(9000)
    assert 0 <= days_left <= 1
    assert 0 <= model <= 1
