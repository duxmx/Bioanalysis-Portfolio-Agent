"""Bioanalysis Portfolio Agent.

A read-only conversational agent over standardized bioanalytical portfolio
data. Portfolio records from a Workfront-shaped project system and sample
counts from a separate sample-tracking system are standardized into one
schema, loaded into SQLite, and exposed as read-only tools that a model may
call but never write through (ADR-0001).

All data the agent uses is synthetic (ADR-0008). Only the backtests read
public trial records (ADR-0014, ADR-0015). Nothing here is validated software and it makes no
regulatory compliance claim.
"""

from __future__ import annotations

# The single definition. pyproject.toml reads this attribute for the
# distribution's version, so the two cannot drift (M0-REQ-01b).
__version__ = "1.1.0"

__all__ = ["__version__"]
