"""How a value is worded. Pure functions, with no database.

Nothing here works out a figure: they arrive from the query layer (ADR-0002), and are
only given units, or said to be unknown.
"""

from __future__ import annotations

from datetime import date

from markdown_it import MarkdownIt
from markupsafe import Markup

UNKNOWN = "unknown"

STATUS = {
    "active": "Active",
    "on_hold": "On hold",
    "planning": "Planning",
    "stopped": "Stopped",
    "complete": "Complete",
    "in_progress": "In progress",
    "not_started": "Not started",
}
PROBLEM = {
    "complete_without_end_date": "Complete, with no completion date",
    "duplicate_study": "The same study recorded twice",
    "missing_value": "A value is missing",
    "no_sample_record": "No record in the sample tracker",
    "start_after_first_milestone": "Starts after its first milestone was due",
    "unknown_study": "Sample record for a study that does not exist",
    "unmapped_value": "A value that could not be mapped",
}
CALL = {
    "answered": "answered",
    "refused": "refused, with a reason",
    "failed": "failed",
    "no_result": "no result",
}
ENDED = {
    "error_max_turns": "it used all the responses it was allowed",
    "error_max_budget_usd": "it reached the cost limit for one question",
    "timed_out": "it ran out of time",
    "wrong_tools": "the session did not have exactly the eight tools, so nothing was asked",
}


def known(value: object) -> object:
    """A value, or the word unknown. Zero is a value."""
    return UNKNOWN if value is None or value == "" else value


def status(value: str | None) -> str:
    return STATUS.get(value or "", value or UNKNOWN)


def problem(value: str) -> str:
    return PROBLEM.get(value, value.replace("_", " "))


def call_status(value: str) -> str:
    return CALL.get(value, value)


def ended(value: str) -> str:
    return ENDED.get(value, f"it ended early ({value})")


def day(value: date | None) -> str:
    return UNKNOWN if value is None else f"{value.day} {value:%b %Y}"


def days(value: float | None) -> str:
    if value is None:
        return UNKNOWN
    return f"{value:g} day" if value == 1 else f"{value:g} days"


def percent(value: float | None) -> str:
    """A share from 0 to 1. One that only rounds to 1 is not called certain."""
    if value is None:
        return UNKNOWN
    return "over 99%" if 0.995 <= value < 1 else f"{value:.0%}"


def chance(value: float | None) -> str:
    """A predicted chance, which the forecaster rounds. It is never certain."""
    if value is None:
        return UNKNOWN
    return "over 99%" if value >= 0.995 else "under 1%" if value < 0.005 else f"{value:.0%}"


def usd(value: float | None) -> str:
    return UNKNOWN if value is None else f"{value:.4f} USD"


_markdown = (
    MarkdownIt("commonmark", {"html": False})
    .enable("table")
    .disable(["link", "image", "autolink", "html_inline", "html_block", "reference"])
)


def answer(text: str) -> Markup:
    """A model's Markdown as HTML that holds only text, lists, emphasis and tables.

    A model repeats text from the data, so its answer is as untrusted as the data is.
    Raw HTML stays text, and nothing becomes a link or an image (M8-REQ-03b).
    """
    tokens = _markdown.parse(text)
    for token in tokens:
        # The page's policy refuses inline styles, which tables use for alignment.
        token.attrs.pop("style", None)
        if token.type in ("heading_open", "heading_close"):
            # Below the page's own headings.
            token.tag = f"h{min(6, int(token.tag[1]) + 3)}"
    return Markup(_markdown.renderer.render(tokens, _markdown.options, {}))
