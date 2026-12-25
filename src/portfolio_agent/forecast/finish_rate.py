"""How fast open work finishes, at each distance from its planned date (M11).

A method for long projects whose plan was last seen some time ago. For each two weeks
before or after the planned date: of what was still open, how much finished? A sponsor or a
phase that is faster or slower than that gets a multiplier, pulled toward 1.

Tested on public trials (ADR-0015). ``forecast_slip`` does not use it: on portfolios like
the product's, the model in ``model.py`` does better.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

WEEKS_2 = 14
# Each multiplier is estimated as if it had this many more finished at the usual rate.
# Chosen on the first extract (specs/m11-fresh-trials/design.md).
SPONSOR_PRIOR = 5
KIND_PRIOR = 20
# A rate from fewer open than this is not trusted, and the last half year before is used.
ENOUGH_OPEN = 50
_HALF_YEAR = 13
_ROUNDS = 15
_FURTHEST = 2_500


@dataclass(frozen=True)
class Work:
    sponsor: str | None
    kind: str | None
    planned_end: date
    # When it finished, or None if it was open at the cutoff.
    ended: date | None


@dataclass(frozen=True)
class FinishRate:
    first: int
    rates: tuple[float, ...]
    beyond: float
    sponsors: dict[str | None, float]
    kinds: dict[str | None, float]

    def _chances(self, work: Work, on: date):
        """From ``on``, each step's length and chance, as a hazard, two weeks at a time."""
        speed = self.sponsors.get(work.sponsor, 1.0) * self.kinds.get(work.kind, 1.0)
        at = (on - work.planned_end).days
        while at < _FURTHEST * WEEKS_2:
            step = at // WEEKS_2
            days = (step + 1) * WEEKS_2 - at
            i = step - self.first
            rate = self.rates[i] if 0 <= i < len(self.rates) else self.beyond if i > 0 else 0.0
            yield at, days, speed * rate * days / WEEKS_2
            at += days

    def late_chance(self, work: Work, on: date) -> float:
        """The chance that it is still open when its planned date has passed."""
        return math.exp(-sum(h for at, _, h in self._chances(work, on) if at < 0))

    def middle(self, work: Work, on: date) -> date:
        """The date by which half of work like this would have finished."""
        gone, needed = 0.0, math.log(2)
        for at, days, hazard in self._chances(work, on):
            if hazard > 0 and gone + hazard >= needed:
                end = work.planned_end + timedelta(days=round(at + days * (needed - gone) / hazard))
                return max(end, on + timedelta(days=1))
            gone += hazard
        return date.max


def learn(history: Sequence[Work], *, seen_from: date, on: date) -> FinishRate:
    """From work that was open on ``seen_from``, as it stood ``on`` a later day."""
    spans = [
        (
            w.sponsor,
            w.kind,
            (seen_from - w.planned_end).days // WEEKS_2,
            ((w.ended or on) - w.planned_end).days // WEEKS_2,
            w.ended is not None,
        )
        for w in history
        # Some were reported later as finished before that day, so they were not open on it.
        if w.ended is None or w.ended >= seen_from
    ]
    first = min(s[2] for s in spans)
    steps = max(s[3] for s in spans) - first + 1
    finished = [0] * steps
    for *_, last, ended in spans:
        finished[last - first] += ended
    sponsors: dict[str | None, float] = defaultdict(lambda: 1.0)
    kinds: dict[str | None, float] = defaultdict(lambda: 1.0)

    for _ in range(_ROUNDS):
        change = [0.0] * (steps + 1)
        for sponsor, kind, start, last, _ended in spans:
            speed = sponsors[sponsor] * kinds[kind]
            change[start - first] += speed
            change[last - first + 1] -= speed
        still_open, total = [], 0.0
        for c in change[:-1]:
            total += c
            still_open.append(total)
        # Smoothed over the step before and after.
        rates = []
        for i in range(steps):
            near = slice(max(0, i - 1), i + 2)
            at_risk = sum(still_open[near])
            rates.append(sum(finished[near]) / at_risk if at_risk > 1e-9 else 0.0)
        so_far = [0.0]
        for rate in rates:
            so_far.append(so_far[-1] + rate)
        for own, other, field, prior in (
            (sponsors, kinds, 0, SPONSOR_PRIOR),
            (kinds, sponsors, 1, KIND_PRIOR),
        ):
            expected: dict[str | None, float] = defaultdict(float)
            found: dict[str | None, int] = defaultdict(int)
            for span in spans:
                usual = so_far[span[3] - first + 1] - so_far[span[2] - first]
                expected[span[field]] += usual * other[span[1 - field]]
                found[span[field]] += span[4]
            for name, usual in expected.items():
                own[name] = (found[name] + prior) / (usual + prior)

    trusted = max((i for i in range(steps) if still_open[i] >= ENOUGH_OPEN), default=steps - 1)
    recent = slice(max(0, trusted - _HALF_YEAR + 1), trusted + 1)
    beyond = sum(finished[recent]) / sum(still_open[recent])
    return FinishRate(first, tuple(rates[: trusted + 1]), beyond, dict(sponsors), dict(kinds))
