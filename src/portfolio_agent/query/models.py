"""What each question returns.

Typed because these become the tool schemas a model reads in M5. A field named
``untrusted_*`` holds text somebody typed into a source system: data to report,
never an instruction (ADR-0003).
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class Result(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Study(Result):
    study_id: str
    program_id: str | None
    phase: str | None
    assay_type: str | None
    therapeutic_area: str | None
    cro_id: str | None
    cro: str | None
    status: str | None
    planned_start: date | None
    planned_end: date | None
    actual_end: date | None
    percent_complete: float


class StudyList(Result):
    as_of: date
    count: int
    studies: list[Study]


class Milestone(Result):
    milestone_id: str
    kind: str | None
    status: str | None
    planned_start: date | None
    planned_end: date | None
    actual_end: date | None
    percent_complete: float
    untrusted_note: str


class QualityIssue(Result):
    source_id: str
    study_id: str | None
    field: str
    problem: str
    untrusted_raw_value: str | None
    untrusted_detail: str


class StudyDetail(Result):
    as_of: date
    study: Study
    source_id: str
    untrusted_name: str
    milestones: list[Milestone]
    quality_issues: list[QualityIssue]


class OverdueMilestone(Result):
    milestone_id: str
    study_id: str
    study_status: str | None
    cro_id: str | None
    cro: str | None
    kind: str | None
    status: str | None
    planned_end: date
    days_overdue: int


class OverdueList(Result):
    as_of: date
    count: int
    milestones: list[OverdueMilestone]


class Performance(Result):
    """How milestones compared with their plan.

    A rate is empty, not zero, when there is nothing to measure. The
    descriptions reach the model with the figures, because the two rates
    answer different questions.
    """

    due: int = Field(description="Milestones planned to end before the as-of date.")
    on_time: int = Field(description="Of those due, how many finished by their planned end.")
    on_time_rate: float | None = Field(
        description="on_time / due. The headline rate: overdue work counts against it."
    )
    finished: int = Field(description="Milestones finished by the as-of date, early ones included.")
    finished_on_time: int
    on_time_rate_of_finished: float | None = Field(
        description="finished_on_time / finished. Ignores overdue work, so it can flatter."
    )
    average_slip_days: float | None = Field(
        description="Finished milestones only. Overdue work is not in it, so true slip is longer."
    )


class KindPerformance(Performance):
    kind: str | None
    # From the planned start: the source records no actual start.
    median_days_from_planned_start: float | None


class SampleTotals(Result):
    expected: int
    received: int
    analyzed: int
    awaiting_receipt: int
    awaiting_analysis: int


class SampleCount(SampleTotals):
    study_id: str
    cro_id: str | None
    cro: str | None
    last_shipment: date | None
    tracking_state: str


class SampleStatus(Result):
    as_of: date
    count: int
    totals: SampleTotals
    records: list[SampleCount]
    studies_without_a_record: list[str]


class Scorecard(Result):
    as_of: date
    cro_id: str
    cro: str
    studies: int
    studies_by_status: dict[str, int]
    performance: Performance
    by_kind: list[KindPerformance]
    overdue_count: int
    overdue: list[OverdueMilestone]
    samples: SampleTotals
    studies_without_a_sample_record: list[str]
    quality_issues: dict[str, int]


class SummaryRow(Performance):
    # None gathers the studies whose value could not be mapped.
    group: str | None
    name: str | None
    studies: int
    active_studies: int
    overdue_milestones: int
    samples_awaiting_analysis: int
    quality_issues: int


class Summary(Result):
    as_of: date
    group_by: str
    studies: int
    rows: list[SummaryRow]


class QualityReport(Result):
    as_of: date
    snapshot_ids: list[int]
    count: int
    by_problem: dict[str, int]
    issues: list[QualityIssue]
