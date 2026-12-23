"""How long a milestone takes, compared with its plan (ADR-0010).

    log(actual days / planned days)
        = overall + CRO effect + type effect + effect of the pair + noise

The CRO and type effects carry what is shared, and the pair effect what is
not, such as a CRO that is slow at only one type of work. Most pairs have three
or fewer finished examples, so every effect is pulled toward none.

A milestone still under way enters as "at least this long". Leaving those out
would teach the model only from work that was quick enough to finish. One that
has taken longer than anything ever finished is left out as stalled: the model
describes work in progress, and nothing says that work is.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from statistics import NormalDist
from typing import Any

from portfolio_agent.forecast.history import Known, State

# Each effect is estimated as if it had this many more examples showing no
# effect. A prototype chose these on generated seeds 9000 to 9029
# (docs/forecasting.md). Do not tune them on the validation seeds.
PRIOR_EXAMPLES = 5
PAIR_PRIOR_EXAMPLES = 3

_STANDARD = NormalDist()
_SMALLEST_SPREAD = 0.01
_MAX_ROUNDS = 5_000
_SETTLED = 1e-7


def _above(z: float) -> float:
    """The chance a standard normal value exceeds ``z``."""
    return 0.5 * math.erfc(z / math.sqrt(2))


def _expected_above(z: float) -> tuple[float, float]:
    """Mean and variance of a standard normal value known to exceed ``z``."""
    # Far out, both the density and the tail underflow; use the known limit.
    hazard = z + 1 / z if z > 30 else _STANDARD.pdf(z) / _above(z)
    return hazard, max(0.0, 1 + z * hazard - hazard * hazard)


def _pair(cro_id: str | None, kind: str | None) -> tuple[str, str] | None:
    return None if cro_id is None or kind is None else (cro_id, kind)


@dataclass(frozen=True)
class Example:
    """One milestone the model learns from."""

    cro_id: str | None
    kind: str | None
    log_ratio: float
    finished: bool

    @property
    def pair(self) -> tuple[str, str] | None:
        return _pair(self.cro_id, self.kind)


def _times_plan(item: Known) -> float | None:
    """How long it has taken as a multiple of its plan, if the plan is usable."""
    planned = item.milestone.planned_days
    # Finishing on the day it started still took some of that day.
    return None if planned is None else max(item.days, 1) / planned


def longest_finished(known: Iterable[Known]) -> float | None:
    """The most times its plan that any finished milestone took."""
    ratios = (_times_plan(k) for k in known if k.state is State.FINISHED)
    return max((r for r in ratios if r is not None), default=None)


def is_stalled(item: Known, longest: float | None) -> bool:
    """Under way for longer, against its plan, than anything that finished."""
    ratio = _times_plan(item)
    return (
        item.state is State.UNDER_WAY
        and ratio is not None
        and longest is not None
        and ratio > longest
    )


def examples(
    known: Iterable[Known], *, finished_only: bool = False, keep_stalled: bool = False
) -> list[Example]:
    """Finished milestones, and those under way that have not stalled.

    A milestone waiting on an earlier one is left out: its clock has not
    started, so its lateness belongs to the one it is waiting for.
    """
    known = list(known)
    longest = longest_finished(known)
    found = []
    for item in known:
        ratio = _times_plan(item)
        finished = item.state is State.FINISHED
        if ratio is None or not (finished or item.state is State.UNDER_WAY):
            continue
        if not finished and (finished_only or item.days < 1):
            continue
        if not keep_stalled and is_stalled(item, longest):
            continue
        milestone = item.milestone
        found.append(Example(milestone.cro_id, milestone.kind, math.log(ratio), finished))
    return found


@dataclass(frozen=True)
class Effect:
    """How one CRO, type or pair compares with the average, and on what evidence."""

    multiplier: float
    finished: int
    under_way: int


@dataclass(frozen=True)
class Model:
    overall: float
    spread: float
    cro_effects: dict[str, float]
    kind_effects: dict[str, float]
    pair_effects: dict[tuple[str, str], float]
    examples: tuple[Example, ...]

    def center(self, cro_id: str | None, kind: str | None) -> float:
        # Unmapped or never seen means no effect, not a guess.
        return (
            self.overall
            + self.cro_effects.get(cro_id, 0.0)
            + self.kind_effects.get(kind, 0.0)
            + self.pair_effects.get(_pair(cro_id, kind), 0.0)
        )

    def days(
        self, cro_id: str | None, kind: str | None, planned: int, quantile: float, so_far: int = 0
    ) -> float:
        """Total days at ``quantile``, given it has already taken ``so_far``."""
        center = self.center(cro_id, kind)
        remaining = 1.0
        if so_far > 0:
            remaining = _above((math.log(so_far / planned) - center) / self.spread)
        tail = remaining * (1 - quantile)
        if tail <= 0:
            # So far beyond the model that it can only say "any day now".
            return float(so_far)
        z = -_STANDARD.inv_cdf(tail) if tail < 1 else -math.inf
        return max(planned * math.exp(center + self.spread * z), float(so_far))

    def _effect(self, field: str, value: object, effects: Mapping[Any, float]) -> Effect:
        own = [e for e in self.examples if value is not None and getattr(e, field) == value]
        finished = sum(e.finished for e in own)
        return Effect(math.exp(effects.get(value, 0.0)), finished, len(own) - finished)

    def cro_effect(self, cro_id: str | None) -> Effect:
        return self._effect("cro_id", cro_id, self.cro_effects)

    def kind_effect(self, kind: str | None) -> Effect:
        return self._effect("kind", kind, self.kind_effects)

    def pair_effect(self, cro_id: str | None, kind: str | None) -> Effect:
        return self._effect("pair", _pair(cro_id, kind), self.pair_effects)


def fit(data: Iterable[Example], *, pairs: bool = True) -> Model:
    """Estimate the effects, alternating two steps until nothing moves.

    First, replace each unfinished milestone by its expected value given that
    it takes at least this long. Then re-estimate the effects as if those were
    observed. (Expectation-maximization for a censored log-normal.)

    ``pairs=False`` is the first version of the model, kept so the backtest can
    show what the pair effect adds.
    """
    data = tuple(data)
    if not any(e.finished for e in data):
        raise ValueError("no finished milestones to learn from")

    # Each group is an effect to estimate: its prior, and its members' indexes.
    cro: dict[Any, float] = {}
    kind: dict[Any, float] = {}
    pair: dict[Any, float] = {}
    groups: list[tuple[dict[Any, float], Any, int, list[int]]] = []
    for effects, field, prior in (
        (cro, "cro_id", PRIOR_EXAMPLES),
        (kind, "kind", PRIOR_EXAMPLES),
        *([(pair, "pair", PAIR_PRIOR_EXAMPLES)] if pairs else []),
    ):
        members: dict[Any, list[int]] = defaultdict(list)
        for i, e in enumerate(data):
            if getattr(e, field) is not None:
                members[getattr(e, field)].append(i)
        for name in sorted(members):
            effects[name] = 0.0
            groups.append((effects, name, prior, members[name]))

    observed = [e.log_ratio for e in data]
    unfinished = [i for i, e in enumerate(data) if not e.finished]
    overall = math.fsum(observed) / len(data)
    centers = [overall] * len(data)
    spread = 0.2

    for _ in range(_MAX_ROUNDS):
        values, variance = list(observed), 0.0
        for i in unfinished:
            mean, share = _expected_above((observed[i] - centers[i]) / spread)
            values[i] = centers[i] + spread * mean
            variance += spread * spread * share

        rest = [v - c for v, c in zip(values, centers, strict=True)]
        step = math.fsum(rest) / len(data)
        moved = abs(step)
        overall += step
        rest = [r - step for r in rest]
        for effects, name, prior, members_of in groups:
            old = effects[name]
            new = math.fsum([rest[i] + old for i in members_of]) / (len(members_of) + prior)
            for i in members_of:
                rest[i] += old - new
            effects[name] = new
            moved = max(moved, abs(new - old))
        centers = [v - r for v, r in zip(values, rest, strict=True)]
        before = spread
        squares = math.fsum([r * r for r in rest]) + variance
        spread = max(math.sqrt(squares / len(data)), _SMALLEST_SPREAD)
        if max(moved, abs(spread - before)) < _SETTLED:
            return Model(overall, spread, cro, kind, pair, data)
    raise RuntimeError(f"the fit did not settle in {_MAX_ROUNDS} rounds")
