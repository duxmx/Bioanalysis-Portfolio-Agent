"""The backtest on portfolios nobody has looked at.

The committed dataset is one draw of the generator, and its result could be
luck. Each seed here gives another, loaded through the same connectors and
standardization as the real one.

Seeds 9000 to 9029 were used to choose the model's settings. Seeds 5000 to
5029 are for checking it, so nothing may be tuned on them.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from contextlib import closing
from pathlib import Path

from portfolio_agent.connectors.mock import MockPortfolioSource, MockSampleTracker
from portfolio_agent.db import connect
from portfolio_agent.forecast.backtest import Backtest, run_backtest
from portfolio_agent.generate import AS_OF, generate
from portfolio_agent.standardize import load


def portfolio(seed: int, study_count: int) -> sqlite3.Connection:
    """A generated portfolio in an in-memory store. The caller closes it."""
    portfolio, samples = generate(seed, study_count)
    conn = connect(":memory:")
    load(
        conn,
        MockPortfolioSource(Path(), payload=portfolio),
        MockSampleTracker(Path(), payload=samples),
        as_of=AS_OF.date(),
        actor="validation",
    )
    return conn


def run_seeds(seeds: Iterable[int], study_count: int) -> list[Backtest]:
    """One backtest per seed, each over its own in-memory store."""
    results = []
    for seed in seeds:
        with closing(portfolio(seed, study_count)) as conn:
            results.append(run_backtest(conn, AS_OF.date()))
    return results
