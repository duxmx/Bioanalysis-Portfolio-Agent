"""What crosses the connector boundary, validated (M1-REQ-01, M1-REQ-02).

Each connector turns its system's JSON into these models. Nothing past this
point knows which project-management or sample-tracking system is behind it,
and nothing past this point sees a raw dictionary.

These are the **source** shapes, not the canonical schema. They keep the
source system's own field names, status codes and mess on purpose: the mess is
what M2 standardizes, and a connector that tidied it would hide the problem
this project exists to show (ADR-0005). ``PortfolioProject`` is therefore
Workfront-shaped, camelCase aliases and all, and ``SampleRecord`` is
snake_case with its own vocabulary.

Field names, types and status codes are verified against Adobe's public API
metadata; see ``docs/workfront-shape.md`` for what was confirmed and what was
inferred.

Adapted from Countersign's ``src/countersign/connectors/models.py``: the
frozen, extra-forbidding base model and the rejected-record pattern are its
design.
"""

from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class _Model(BaseModel):
    # frozen: a record read from a source system is evidence, and nothing
    # downstream should be able to edit it in place.
    # extra=forbid: an unexpected key means the source shape changed, which
    # should be a rejected record rather than a silently ignored field.
    model_config = ConfigDict(frozen=True, extra="forbid", populate_by_name=True)


class _SourceRecord(_Model):
    """A record that parsed, with the original beside it.

    Parsing rewrites a value (a date string becomes a datetime), so the parsed
    fields cannot say what the source system actually sent (ADR-0006).
    """

    source_record: dict[str, object] = Field(default_factory=dict, repr=False)


class ProjectStatus(StrEnum):
    """Workfront's built-in project status codes (``ProjectStatusEnum``).

    All nine are listed because a real response can carry any of them. The
    generator uses the first five; Adobe sets the last four during
    project-request approval.
    """

    PLANNING = "PLN"
    CURRENT = "CUR"
    ON_HOLD = "ONH"
    COMPLETE = "CPL"
    DEAD = "DED"
    REQUESTED = "REQ"
    APPROVED = "APR"
    REJECTED = "REJ"
    IDEA = "IDA"


class TaskStatus(StrEnum):
    """Workfront's built-in task status codes.

    ``CPL`` means Complete on both objects, but the two enumerations are
    otherwise unrelated: a project is never ``INP`` and a task is never
    ``ONH``. M2 maps each separately.
    """

    NEW = "NEW"
    IN_PROGRESS = "INP"
    COMPLETE = "CPL"
    COMPLETE_PENDING_APPROVAL = "CPA"
    COMPLETE_PENDING_ISSUES = "CPI"


class PortfolioProject(_SourceRecord):
    """One study, as the project-management system holds it.

    ``parameter_values`` holds the custom form fields under ``DE:``-prefixed
    keys. That shape is this project's assumption, not verified Workfront
    behavior (``docs/workfront-shape.md``), and it is confined to this model
    and the connector: the canonical schema does not depend on it.
    """

    id: str = Field(min_length=1, alias="ID")
    name: str = Field(alias="name")
    status: ProjectStatus = Field(alias="status")
    planned_start_date: datetime | None = Field(default=None, alias="plannedStartDate")
    planned_completion_date: datetime | None = Field(default=None, alias="plannedCompletionDate")
    actual_completion_date: datetime | None = Field(default=None, alias="actualCompletionDate")
    percent_complete: float = Field(default=0.0, ge=0, le=100, alias="percentComplete")
    portfolio_id: str | None = Field(default=None, alias="portfolioID")
    program_id: str | None = Field(default=None, alias="programID")
    parameter_values: dict[str, str | None] = Field(default_factory=dict, alias="parameterValues")


class PortfolioTask(_SourceRecord):
    """One milestone within a study.

    ``untrusted_note`` is free text someone typed into the source system. It
    is data, never an instruction, and the name says so wherever a model can
    see it (ADR-0003).
    """

    id: str = Field(min_length=1, alias="ID")
    name: str = Field(alias="name")
    status: TaskStatus = Field(alias="status")
    project_id: str = Field(min_length=1, alias="projectID")
    planned_start_date: datetime | None = Field(default=None, alias="plannedStartDate")
    planned_completion_date: datetime | None = Field(default=None, alias="plannedCompletionDate")
    actual_completion_date: datetime | None = Field(default=None, alias="actualCompletionDate")
    percent_complete: float = Field(default=0.0, ge=0, le=100, alias="percentComplete")
    milestone_id: str | None = Field(default=None, alias="milestoneID")
    untrusted_note: str = Field(default="", alias="description")


class SampleRecord(_SourceRecord):
    """Per-study sample counts, from the sample-tracking system.

    A different shape on purpose: snake_case, its own identifier, and its own
    status words rather than Workfront's codes. ``study_ref`` is this system's
    spelling of the study ID, which does not always match the portfolio's
    (M1-REQ-05b).
    """

    record_id: str = Field(min_length=1)
    study_ref: str
    samples_expected: int = Field(ge=0)
    samples_received: int = Field(ge=0)
    samples_analyzed: int = Field(ge=0)
    last_shipment: date | None = None
    tracking_state: str = ""
    """This system's own status word, for example "awaiting shipment". Never
    a Workfront code; M2 maps the vocabularies."""


class RejectedRecord(_Model):
    """A record a connector could not turn into a model.

    Reported rather than dropped, so a person can see it (M1-REQ-01d). Raising
    instead would let one malformed record hide every other record in the
    batch.
    """

    source_id: str
    reason: str
    raw: dict[str, object] = Field(default_factory=dict)
    """The record exactly as it arrived, so the rejection can be reviewed
    (ADR-0006)."""


class PortfolioBatch(_Model):
    """One read of the project system: what parsed, and what did not."""

    projects: tuple[PortfolioProject, ...] = ()
    tasks: tuple[PortfolioTask, ...] = ()
    rejected: tuple[RejectedRecord, ...] = ()


class SampleBatch(_Model):
    """One read of the sample-tracking system."""

    records: tuple[SampleRecord, ...] = ()
    rejected: tuple[RejectedRecord, ...] = ()
