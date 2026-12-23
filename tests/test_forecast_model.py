"""The duration model, on data whose answer is known (ADR-0010)."""

from __future__ import annotations

import math
import random
from datetime import date, timedelta

import pytest

from portfolio_agent.forecast.history import Milestone, State, known_on
from portfolio_agent.forecast.model import (
    Example,
    examples,
    fit,
    is_stalled,
    longest_finished,
)

DAY = date(2026, 1, 1)


def _milestone(n, start, planned, took=None, study="ST-001", status="active"):
    begin = DAY + timedelta(days=start)
    return Milestone(
        milestone_id=f"T-{n}",
        study_id=study,
        study_status=status,
        cro_id="CRO-01",
        cro="One",
        kind="Data QC",
        planned_start=begin,
        planned_end=begin + timedelta(days=planned),
        actual_end=None if took is None else begin + timedelta(days=took),
    )


def _sample(count, *, limit=None):
    """CRO a is 30% slower than b, and type x 20% slower than y.

    With ``limit``, anything slower than that multiple of its plan is still
    unfinished, as slow work is in a real portfolio.
    """
    rng = random.Random(1)
    found = []
    for _ in range(count):
        cro, kind = rng.choice("ab"), rng.choice("xy")
        center = math.log(1.3 if cro == "a" else 1.0) + math.log(1.2 if kind == "x" else 1.0)
        value = center + rng.gauss(0, 0.2)
        unfinished = limit is not None and value > math.log(limit)
        found.append(Example(cro, kind, math.log(limit) if unfinished else value, not unfinished))
    return found


def test_cro_and_type_effects_are_recovered_separately():
    """Covers: M4-REQ-01a"""
    model = fit(_sample(300), pairs=False)
    cro = math.exp(model.cro_effects["a"] - model.cro_effects["b"])
    kind = math.exp(model.kind_effects["x"] - model.kind_effects["y"])
    assert cro == pytest.approx(1.3, rel=0.08)
    assert kind == pytest.approx(1.2, rel=0.08)
    assert model.spread == pytest.approx(0.2, rel=0.08)


def test_an_unseen_pair_uses_the_cro_and_type_effects():
    """CRO a is slow at everything and type x is slow everywhere, so 156 days.

    The forecast uses both effects and still falls short, because part of each
    is credited to the pairs that were seen. docs/forecasting.md lists this.

    Covers: M4-REQ-01a
    """
    rng = random.Random(4)
    data = [
        Example(cro, kind, math.log(center) + rng.gauss(0, 0.05), True)
        for cro in "abcdef"
        for kind in "uvwxyz"
        if (cro, kind) != ("a", "x")
        for center in [(1.3 if cro == "a" else 1.0) * (1.2 if kind == "x" else 1.0)]
        for _ in range(10)
    ]
    model = fit(data)
    assert ("a", "x") not in model.pair_effects
    assert max(130, model.days("b", "x", 100, 0.5)) < model.days("a", "x", 100, 0.5) < 156


def test_a_cro_slow_at_one_type_only_is_not_called_slow_at_everything():
    """What the first model could not represent.

    Covers: M4-REQ-01a, ADR-0010
    """
    rng = random.Random(2)
    data = [
        Example(cro, kind, rng.gauss(math.log(1.5) if (cro, kind) == ("a", "x") else 0, 0.05), True)
        for cro in "abcd"
        for kind in "wxyz"
        for _ in range(12)
    ]
    model, first = fit(data), fit(data, pairs=False)
    assert model.days("a", "x", 100, 0.5) == pytest.approx(150, rel=0.1)
    assert model.days("a", "y", 100, 0.5) == pytest.approx(100, rel=0.05)
    assert first.days("a", "x", 100, 0.5) < 135
    assert first.days("a", "y", 100, 0.5) > model.days("a", "y", 100, 0.5) + 3


def test_a_pair_with_one_example_is_pulled_toward_none():
    """Covers: M4-REQ-01b"""
    steady = [Example(c, k, 0.0, True) for c in "abc" for k in "xyz" for _ in range(10)]
    effect = fit([*steady, Example("a", "new", math.log(2), True)]).pair_effect("a", "new")
    assert 1.0 < effect.multiplier < 1.25
    assert (effect.finished, effect.under_way) == (1, 0)


def test_work_open_longer_than_anything_finished_is_stalled():
    """Covers: M4-REQ-05a"""
    study = [_milestone(1, 0, 10, took=20)]
    for n, planned in ((2, 20), (3, 19)):
        study.append(_milestone(n, 0, planned, study=f"ST-00{n}"))
    known = known_on(study, DAY + timedelta(days=40))
    longest = longest_finished(known)
    assert longest == 2.0
    assert [is_stalled(k, longest) for k in known] == [False, False, True]
    assert [e.finished for e in examples(known)] == [True, False]
    assert len(examples(known, keep_stalled=True)) == 3


def test_nothing_is_stalled_without_finished_work_to_compare_with():
    """Covers: M4-REQ-05a"""
    (item,) = known_on([_milestone(1, 0, 10)], DAY + timedelta(days=400))
    assert not is_stalled(item, longest_finished([item]))


def test_ignoring_unfinished_work_makes_slips_look_shorter():
    """The reason unfinished milestones are used at all.

    Covers: M4-REQ-02a, ADR-0010
    """
    data = _sample(300, limit=1.3)
    full = fit(data)
    finished_only = fit(e for e in data if e.finished)
    truth = 156
    assert full.days("a", "x", 100, 0.5) == pytest.approx(truth, rel=0.08)
    assert finished_only.days("a", "x", 100, 0.5) < 0.85 * truth


def test_an_effect_with_few_examples_is_pulled_toward_none():
    """Covers: M4-REQ-01b"""
    steady = [Example("steady", "x", 0.0, True)] * 50
    one = fit([*steady, Example("new", "x", math.log(2), True)])
    many = fit([*steady, *[Example("new", "x", math.log(2), True)] * 50])
    assert 1.0 < one.cro_effect("new").multiplier < 1.2
    assert many.cro_effect("new").multiplier > one.cro_effect("new").multiplier
    assert (one.cro_effect("new").finished, one.cro_effect("new").under_way) == (1, 0)


@pytest.mark.parametrize("cro", [None, "never seen"])
def test_an_unknown_cro_has_no_effect(cro):
    """Covers: M4-REQ-01b, ADR-0005"""
    model = fit([*_sample(200), Example(None, "x", 0.1, True)])
    effect = model.cro_effect(cro)
    assert (effect.multiplier, effect.finished) == (1.0, 0)
    assert model.center(cro, "x") == model.overall + model.kind_effects["x"]


def test_time_already_taken_only_raises_the_forecast():
    """Covers: M4-REQ-02a, M4-REQ-03b"""
    model = fit(_sample(500))
    forecasts = [model.days("a", "x", 100, 0.5, so_far) for so_far in (0, 100, 160, 300, 10_000)]
    assert forecasts == sorted(forecasts)
    assert all(f >= s for f, s in zip(forecasts, (0, 100, 160, 300, 10_000), strict=True))
    quantiles = [model.days("a", "x", 100, q, 120) for q in (0.05, 0.25, 0.5, 0.75, 0.95)]
    assert quantiles == sorted(quantiles)


def test_identical_history_does_not_break_the_fit():
    """Covers: M4-REQ-01a"""
    model = fit([Example("a", "x", 0.0, True)] * 3)
    assert model.days("a", "x", 40, 0.5) == pytest.approx(40)


def test_nothing_finished_is_refused():
    """Covers: M4-REQ-01a"""
    with pytest.raises(ValueError, match="no finished milestones"):
        fit([Example("a", "x", 0.0, False)])


def test_each_milestone_is_placed_by_what_was_known_that_day():
    """Covers: M4-REQ-02a, M4-REQ-04a"""
    study = [
        _milestone(1, 0, 10, took=12),
        _milestone(2, 12, 10, took=30),
        _milestone(3, 22, 10),
        _milestone(4, 60, 10),
    ]
    known = known_on(study, DAY + timedelta(days=25))
    assert [(k.state, k.days) for k in known] == [
        (State.FINISHED, 12),
        (State.UNDER_WAY, 13),
        (State.WAITING, 3),
        (State.NOT_STARTED, 0),
    ]
    assert known_on(study, DAY + timedelta(days=12))[0].state is State.FINISHED
    assert known_on(study, DAY + timedelta(days=11))[0].state is State.UNDER_WAY


def test_only_finished_work_and_work_under_way_are_learned_from():
    """A waiting milestone's clock has not started.

    Covers: M4-REQ-02a
    """
    study = [_milestone(1, 0, 10, took=12), _milestone(2, 12, 10), _milestone(3, 22, 10)]
    study.append(_milestone(4, 0, 0, took=5, study="ST-002"))
    known = known_on(study, DAY + timedelta(days=40))
    learned = examples(known, keep_stalled=True)
    assert [(e.finished, round(math.exp(e.log_ratio), 2)) for e in learned] == [
        (True, 1.2),
        (False, 2.8),
    ]
    assert len(examples(known, finished_only=True)) == 1
