"""The vocabularies raw values map to, kept by hand (ADR-0005).

A person who knows these organizations can read this file and disagree with a
line of it, which is the point: no spelling is matched by similarity. A value
that is not here becomes a ``quality_issues`` row, and adding it is a reviewed
change.

Deliberately not imported from ``generate.py``. A table derived from the code
that made the mess would agree with it by construction.
"""

from __future__ import annotations

from portfolio_agent.connectors.models import ProjectStatus, TaskStatus

# cro_id: (canonical name, every spelling known to mean it).
CROS: dict[str, tuple[str, tuple[str, ...]]] = {
    "CRO-01": (
        "Northbay Bioanalytics",
        ("Northbay Bioanalytics", "NorthBay Bio", "northbay bioanalytics inc."),
    ),
    "CRO-02": ("Dunmarrow Pharma Services", ("Dunmarrow Pharma Services", "Dunmarrow Pharma Svcs")),
    "CRO-03": ("Mereton Laboratories", ("Mereton Laboratories", "MERETON LABORATORIES")),
    "CRO-04": ("Ostrelby Analytical", ("Ostrelby Analytical",)),
    "CRO-05": ("Pinehurst Bioassay Group", ("Pinehurst Bioassay Group", "Pinehurst Bioassay")),
    "CRO-06": ("Torvane Clinical Labs", ("Torvane Clinical Labs",)),
    "CRO-07": ("Brackwen Biometrics", ("Brackwen Biometrics",)),
    "CRO-08": ("Quillon Bioanalysis", ("Quillon Bioanalysis", "Quillon Bioanalysis Ltd")),
}

ALIASES: dict[str, str] = {
    alias: cro_id for cro_id, (_, aliases) in CROS.items() for alias in aliases
}

# The request-approval codes (REQ, APR, REJ, IDA) describe a study that has not
# been agreed to yet. Nothing here says how to count one, so they are reported.
STUDY_STATUS: dict[str, str] = {
    ProjectStatus.PLANNING: "planning",
    ProjectStatus.CURRENT: "active",
    ProjectStatus.ON_HOLD: "on_hold",
    ProjectStatus.COMPLETE: "complete",
    ProjectStatus.DEAD: "stopped",
}

# CPA and CPI mean complete with something outstanding. Calling that complete
# would flatter an on-time rate, and calling it open would do the reverse.
MILESTONE_STATUS: dict[str, str] = {
    TaskStatus.NEW: "not_started",
    TaskStatus.IN_PROGRESS: "in_progress",
    TaskStatus.COMPLETE: "complete",
}


def _same(*values: str) -> dict[str, str]:
    return {value: value for value in values}


PHASES = _same("Phase 1", "Phase 1b", "Phase 2", "Phase 2b", "Phase 3")
ASSAY_TYPES = _same("PK", "ADA", "Biomarker")
MILESTONE_KINDS = _same(
    "Method transfer",
    "Sample receipt",
    "Sample analysis",
    "Data QC",
    "Bioanalytical report",
    "Study closeout",
)
