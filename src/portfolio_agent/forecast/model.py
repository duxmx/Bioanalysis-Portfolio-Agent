"""How long a milestone takes, compared with its plan (ADR-0010).

    log(actual days / planned days) = overall + CRO effect + type effect + noise

The two effects are estimated separately, because most pairs of CRO and type
have three or fewer finished examples. A milestone still under way enters as
"at least this long". Leaving those out would teach the model only from work
that was quick enough to finish.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from statistics import NormalDist

from portfolio_agent.forecast.history import Known, State

# Each effect is estimated as if it had this many more examples showing no
# effect. Set before the backtest was first run (specs/m4-forecasting).
PRIOR_EXAMPLES = 5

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


@dataclass(frozen=True)
class Example:
    """One milestone the model learns from."""

    cro_id: str | None
    kind: str | None
    log_ratio: float
    finished: bool


def examples(known: Iterable[Known], *, finished_only: bool = False) -> list[Example]:
    """Finished milestones, and unless told otherwise those under way.

    A milestone waiting on an earlier one is left out: its clock has not
    started, so its lateness belongs to the one it is waiting for.
    """
    found = []
    for item in known:
        planned = item.milestone.planned_days
        finished = item.state is State.FINISHED
        if planned is None or not (finished or item.state is State.UNDER_WAY):
            continue
        if not finished and (finished_only or item.days < 1):
            continue
        # Finishing on the day it started still took some of that day.
        ratio = math.log(max(item.days, 1) / planned)
        found.append(Example(item.milestone.cro_id, item.milestone.kind, ratio, finished))
    return found


@dataclass(frozen=True)
class Effect:
    """How one CRO or one type compares with the average, and on what evidence."""

    multiplier: float
    finished: int
    under_way: int


@dataclass(frozen=True)
class Model:
    overall: float
    spread: float
    cro_effects: dict[str, float]
    kind_effects: dict[str, float]
    examples: tuple[Example, ...]

    def center(self, cro_id: str | None, kind: str | None) -> float:
        # Unmapped or never seen means no effect, not a guess.
        return self.overall + self.cro_effects.get(cro_id, 0.0) + self.kind_effects.get(kind, 0.0)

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

    def _effect(self, field: str, value: str | None, effects: dict[str, float]) -> Effect:
        own = [e for e in self.examples if value is not None and getattr(e, field) == value]
        finished = sum(e.finished for e in own)
        return Effect(math.exp(effects.get(value, 0.0)), finished, len(own) - finished)

    def cro_effect(self, cro_id: str | None) -> Effect:
        return self._effect("cro_id", cro_id, self.cro_effects)

    def kind_effect(self, kind: str | None) -> Effect:
        return self._effect("kind", kind, self.kind_effects)


def fit(data: Iterable[Example]) -> Model:
    """Estimate the effects, alternating two steps until nothing moves.

    First, replace each unfinished milestone by its expected value given that
    it takes at least this long. Then re-estimate the effects as if those were
    observed. (Expectation-maximization for a censored log-normal.)
    """
    data = tuple(data)
    if not any(e.finished for e in data):
        raise ValueError("no finished milestones to learn from")
    by_cro: dict[str, list[int]] = defaultdict(list)
    by_kind: dict[str, list[int]] = defaultdict(list)
    for i, e in enumerate(data):
        if e.cro_id is not None:
            by_cro[e.cro_id].append(i)
        if e.kind is not None:
            by_kind[e.kind].append(i)
    cro = dict.fromkeys(sorted(by_cro), 0.0)
    kind = dict.fromkeys(sorted(by_kind), 0.0)
    overall = math.fsum(e.log_ratio for e in data) / len(data)
    spread = 0.2

    for _ in range(_MAX_ROUNDS):
        values, variances = [], []
        for e in data:
            value, variance = e.log_ratio, 0.0
            if not e.finished:
                center = overall + cro.get(e.cro_id, 0.0) + kind.get(e.kind, 0.0)
                mean, share = _expected_above((e.log_ratio - center) / spread)
                value, variance = center + spread * mean, spread * spread * share
            values.append(value)
            variances.append(variance)

        before = [overall, spread, *cro.values(), *kind.values()]
        pairs = list(zip(data, values, strict=True))
        overall = math.fsum(
            v - cro.get(e.cro_id, 0.0) - kind.get(e.kind, 0.0) for e, v in pairs
        ) / len(data)
        for name, own in by_cro.items():
            rest = (values[i] - overall - kind.get(data[i].kind, 0.0) for i in own)
            cro[name] = math.fsum(rest) / (len(own) + PRIOR_EXAMPLES)
        for name, own in by_kind.items():
            rest = (values[i] - overall - cro.get(data[i].cro_id, 0.0) for i in own)
            kind[name] = math.fsum(rest) / (len(own) + PRIOR_EXAMPLES)
        squares = (
            (v - overall - cro.get(e.cro_id, 0.0) - kind.get(e.kind, 0.0)) ** 2 + variance
            for (e, v), variance in zip(pairs, variances, strict=True)
        )
        spread = max(math.sqrt(math.fsum(squares) / len(data)), _SMALLEST_SPREAD)
        after = [overall, spread, *cro.values(), *kind.values()]
        if max(abs(a - b) for a, b in zip(after, before, strict=True)) < _SETTLED:
            return Model(overall, spread, cro, kind, data)
    raise RuntimeError(f"the fit did not settle in {_MAX_ROUNDS} rounds")
