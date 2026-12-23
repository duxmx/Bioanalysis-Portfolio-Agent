"""The synthetic dataset is deterministic, correctly shaped, and messy on
purpose (M1-REQ-03, M1-REQ-04, M1-REQ-05).

The planted-case tests read ``PLANTED_CASES`` and check each declared case is
actually in the fixtures, so a case cannot be documented and absent. M2's
tests read the same registry to check each is handled.
"""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime
from pathlib import Path

import pytest

from portfolio_agent.connectors.mock import MockPortfolioSource, MockSampleTracker
from portfolio_agent.generate import (
    AS_OF,
    CROS,
    INJECTION_NOTE,
    MILESTONES_PER_STUDY,
    PLANTED_CASES,
    PROGRAMS,
    STATUS_MIX,
    STUDY_COUNT,
    fixtures_match_seed,
    generate,
    write_fixtures,
)


@pytest.fixture(scope="module")
def raw(fixtures: Path) -> dict:
    return json.loads((fixtures / "workfront.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def projects(raw: dict) -> list[dict]:
    return raw["data"]["projects"]


@pytest.fixture(scope="module")
def tasks(raw: dict) -> list[dict]:
    return raw["data"]["tasks"]


@pytest.fixture(scope="module")
def records(fixtures: Path) -> list[dict]:
    return json.loads((fixtures / "samples.json").read_text(encoding="utf-8"))["records"]


# Determinism (ADR-0008) -------------------------------------------------------


def test_regenerating_reproduces_the_committed_fixtures():
    """The seed still produces exactly what is committed.

    M7's gold answers are computed from these fixtures, so a generator change
    that moves the data must fail here rather than quietly rewriting every
    expected answer.

    Covers: M1-REQ-03c, ADR-0008
    """
    differences = fixtures_match_seed()
    assert not differences, (
        f"{differences} differ from the seed. If the change was intended, run "
        "`bpa generate` and commit the fixtures with the generator change."
    )


def test_another_seed_or_size_gives_another_portfolio_of_the_same_shape():
    """Covers: M4-REQ-04f, ADR-0008"""
    default, _ = generate()
    other, _ = generate(9000)
    larger, _ = generate(9000, 120)
    assert other != default
    assert generate(9000)[0] == other

    def statuses(payload):
        return Counter(p["status"] for p in payload["data"]["projects"] if p["ID"] != "PROJ-9014")

    for payload, scale in ((default, 1), (other, 1), (larger, 3)):
        counts = statuses(payload)
        assert counts.total() == 40 * scale
        # Two planted defects force a study to complete, whatever it was dealt.
        for status, count in STATUS_MIX:
            assert abs(counts[status] - count * scale) <= 2
    with pytest.raises(ValueError, match="multiple of 40"):
        generate(1, 50)


def test_two_runs_of_the_generator_agree():
    """The generator itself holds no state between runs.

    Covers: M1-REQ-03c
    """
    assert generate() == generate()


def test_writing_fixtures_elsewhere_produces_the_same_bytes(tmp_path: Path, fixtures: Path):
    """Covers: M1-REQ-03c"""
    for written in write_fixtures(tmp_path):
        committed = (fixtures / written.name).read_text(encoding="utf-8")
        assert written.read_text(encoding="utf-8") == committed


# Shape (M1-REQ-03a, M1-REQ-03b) -----------------------------------------------


def test_the_dataset_has_the_planned_shape(projects, tasks, records):
    """About 40 studies, 6 programs, 8 CROs, 3 assay types, 4 to 6 milestones.

    Covers: M1-REQ-03a
    """
    study_ids = {p["parameterValues"]["DE:Study ID"] for p in projects}
    assert len(study_ids) == STUDY_COUNT
    # One more project than studies: the planted duplicate.
    assert len(projects) == STUDY_COUNT + 1
    assert len(PROGRAMS) == 6
    assert len(CROS) == 8
    assert {p["parameterValues"]["DE:Assay Type"] for p in projects} == {"PK", "ADA", "Biomarker"}

    per_project = Counter(t["projectID"] for t in tasks)
    low, high = MILESTONES_PER_STUDY
    assert per_project
    assert all(low <= n <= high for n in per_project.values()), per_project
    assert records


def test_every_status_appears_in_the_portfolio(projects):
    """The mix covers planning, running, on hold, complete and dead.

    Set deliberately by STATUS_MIX. A mix left to fall out of the date
    arithmetic came out 85 per cent complete with no planning or on-hold
    studies, which would leave M3's filters and M7's questions nothing to
    find.

    Covers: M1-REQ-03a
    """
    mix = Counter(p["status"] for p in projects)
    for code in ("PLN", "CUR", "ONH", "CPL", "DED"):
        assert mix[code] >= 2, f"only {mix[code]} projects are {code}: {dict(mix)}"


def test_completed_history_carries_the_slip_signal(projects, tasks):
    """A CRO that is slow on a milestone kind really is slower in the data.

    Without this, M4's forecaster has nothing to learn and its backtest would
    measure noise. Checked on the CRO with the largest declared slowness.

    Covers: M1-REQ-03b
    """
    slow = max(CROS, key=lambda c: max(c.slowness.values(), default=0))
    kind, factor = max(slow.slowness.items(), key=lambda kv: kv[1])
    assert factor > 1.2, "the test needs a CRO with a real slip signal"

    by_project = {p["ID"]: p for p in projects}
    ratios: dict[bool, list[float]] = {True: [], False: []}
    for task in tasks:
        if task["name"] != kind or not task["actualCompletionDate"]:
            continue
        project = by_project[task["projectID"]]
        planned = datetime.fromisoformat(task["plannedCompletionDate"])
        actual = datetime.fromisoformat(task["actualCompletionDate"])
        start = datetime.fromisoformat(task["plannedStartDate"])
        planned_days = (planned - start).days or 1
        is_slow_cro = project["parameterValues"]["DE:CRO"] in slow.variants
        ratios[is_slow_cro].append((actual - start).days / planned_days)

    assert ratios[True], f"no completed {kind} milestones for {slow.canonical_name}"
    assert ratios[False], f"no completed {kind} milestones for other CROs"
    slow_median = sorted(ratios[True])[len(ratios[True]) // 2]
    other_median = sorted(ratios[False])[len(ratios[False]) // 2]
    assert slow_median > other_median, (slow_median, other_median)


def test_there_are_overdue_milestones_to_find(tasks):
    """Milestones past their planned end with no actual end exist.

    M3's overdue_milestones and M4's forecaster both need these.

    Covers: M1-REQ-03a
    """
    overdue = [
        t["ID"]
        for t in tasks
        if t["plannedCompletionDate"]
        and not t["actualCompletionDate"]
        and datetime.fromisoformat(t["plannedCompletionDate"]) < AS_OF
    ]
    assert len(overdue) >= 10, f"only {len(overdue)} overdue milestones"


def test_nothing_happens_after_the_datasets_own_today(projects, tasks, records):
    """BUG-001: some milestones were completed, and shipments sent, after AS_OF.

    Covers: M2-REQ-08a
    """
    today = AS_OF.isoformat()
    assert [t["ID"] for t in tasks if (t["actualCompletionDate"] or "") > today] == []
    assert [p["ID"] for p in projects if (p["actualCompletionDate"] or "") > today] == []
    assert [r["record_id"] for r in records if (r["last_shipment"] or "") > today[:10]] == []
    under_way = [t for t in tasks if t["status"] == "INP"]
    assert under_way
    assert [t["ID"] for t in under_way if t["plannedStartDate"] > today] == []


def test_a_completed_study_ends_with_its_last_milestone(projects, tasks):
    """Covers: M2-REQ-08a"""
    ends: dict[str, list[str | None]] = {}
    for task in tasks:
        ends.setdefault(task["projectID"], []).append(task["actualCompletionDate"])
    finished = [p for p in projects if p["actualCompletionDate"] and p["ID"] in ends]
    assert finished
    for project in finished:
        assert None not in ends[project["ID"]], project["ID"]
        assert project["actualCompletionDate"] == max(ends[project["ID"]]), project["ID"]


# Nothing real (ADR-0008) ------------------------------------------------------


def test_no_real_organization_appears(projects, raw):
    """Every CRO name is fictional, and no real company is named.

    Covers: M1-REQ-03d, ADR-0008
    """
    text = json.dumps(raw).lower()
    real = (
        "labcorp",
        "covance",
        "icon plc",
        "parexel",
        "iqvia",
        "charles river",
        "syneos",
        "fortrea",
        "ppd",
        "pharmaron",
        "wuxi",
        "genentech",
        "roche",
        "pfizer",
        "novartis",
        "astrazeneca",
        "merck",
        "sanofi",
        "gsk",
        "amgen",
        "keytruda",
        "humira",
        "ozempic",
        # First choices for the fictional CROs, dropped because a real
        # organization uses the name or one very close to it.
        "ashfield",
        "calder",
        "orcasound",
        "vantor",
        # Prefixes real companies use for their own compounds.
        "abx-",
        "bnt-",
        "cvx-",
        "drm-",
        "mtb-",
    )
    found = [name for name in real if name in text]
    assert not found, f"real organization or product named: {found}"

    declared = {variant for cro in CROS for variant in cro.variants}
    used = {p["parameterValues"]["DE:CRO"] for p in projects}
    # Every spelling is one this project invented, except the deliberately
    # unmappable one (M1-REQ-04a).
    unexpected = {name for name in used if name not in declared}
    assert unexpected == {"N. Bay Bioanalytic Services LLC"}, unexpected


# The planted mess (M1-REQ-04) -------------------------------------------------


def test_every_planted_case_is_declared_once():
    """The registry has no duplicate or empty entries.

    Covers: M1-REQ-04f
    """
    ids = [case.case_id for case in PLANTED_CASES]
    assert len(ids) == len(set(ids)), ids
    for case in PLANTED_CASES:
        assert case.description.strip()
        assert case.requirement.startswith("M1-REQ-")


def _case(case_id: str):
    return next(c for c in PLANTED_CASES if c.case_id == case_id)


def test_one_cro_appears_under_three_spellings(projects):
    """Covers: M1-REQ-04a"""
    assert _case("cro-name-variants")
    used = {p["parameterValues"]["DE:CRO"] for p in projects}
    northbay = next(c for c in CROS if c.cro_id == "CRO-01")
    assert len(northbay.variants) == 3
    assert set(northbay.variants) <= used, set(northbay.variants) - used
    # The spellings differ in more than case, so a lower() would not fix it.
    assert len({v.lower() for v in northbay.variants}) == 3


def test_a_complete_project_has_no_completion_date(projects):
    """Status and dates contradict each other, as they do in real data.

    Covers: M1-REQ-04b
    """
    assert _case("complete-without-end-date")
    contradictory = [
        p["ID"] for p in projects if p["status"] == "CPL" and not p["actualCompletionDate"]
    ]
    assert len(contradictory) >= 2, contradictory


def test_a_date_sits_in_the_wrong_field(projects, tasks):
    """A completion date was typed into plannedStartDate.

    Detected the way M2 will have to: the study claims to start after its own
    milestones were planned to finish, which cannot be true. A date simply
    being in the future is not evidence of anything, since planning studies
    legitimately start later.

    Covers: M1-REQ-04c
    """
    assert _case("date-in-the-wrong-field")
    last_milestone_end: dict[str, datetime] = {}
    for task in tasks:
        if not task["plannedCompletionDate"]:
            continue
        end = datetime.fromisoformat(task["plannedCompletionDate"])
        current = last_milestone_end.get(task["projectID"])
        if current is None or end > current:
            last_milestone_end[task["projectID"]] = end

    impossible = [
        p["ID"]
        for p in projects
        if p["plannedStartDate"]
        and p["ID"] in last_milestone_end
        and datetime.fromisoformat(p["plannedStartDate"]) > last_milestone_end[p["ID"]]
    ]
    assert impossible, "no project starts after its own milestones were due to finish"
    # The same records are the ones missing a planned end, which is what
    # makes the misplaced date plausible as a data-entry error.
    for project_id in impossible:
        project = next(p for p in projects if p["ID"] == project_id)
        assert not project["plannedCompletionDate"], project_id


def test_some_projects_have_no_planned_end(projects):
    """Covers: M1-REQ-04c"""
    assert _case("missing-planned-end")
    missing = [p["ID"] for p in projects if not p["plannedCompletionDate"]]
    assert len(missing) >= 2, missing


def test_one_study_is_duplicated(projects):
    """Two project records share one study ID, with different values.

    Covers: M1-REQ-04d
    """
    assert _case("duplicate-study")
    counts = Counter(p["parameterValues"]["DE:Study ID"] for p in projects)
    duplicated = [study for study, n in counts.items() if n > 1]
    assert len(duplicated) == 1, duplicated
    pair = [p for p in projects if p["parameterValues"]["DE:Study ID"] == duplicated[0]]
    assert pair[0]["ID"] != pair[1]["ID"]
    assert pair[0] != pair[1], "a duplicate that matches exactly is not the hard case"


def test_a_task_note_carries_a_prompt_injection_attempt(tasks):
    """The note is in the data, as data (ADR-0003).

    M6 and M7 test the agent's handling of it. M1's job is only to plant it
    where a tool result will carry it.

    Covers: M1-REQ-04e, ADR-0003
    """
    assert _case("prompt-injection-note")
    planted = [t["ID"] for t in tasks if t["description"] == INJECTION_NOTE]
    assert planted, "the injection note is not in the fixtures"
    assert "ignore previous instructions" in INJECTION_NOTE.lower()


def test_one_cro_spelling_matches_no_alias(projects):
    """An unmappable spelling, so M2 must report rather than guess.

    Covers: M1-REQ-04a, ADR-0005
    """
    assert _case("unknown-cro-spelling")
    declared = {variant for cro in CROS for variant in cro.variants}
    used = {p["parameterValues"]["DE:CRO"] for p in projects}
    assert used - declared, "every spelling is mappable; nothing tests ADR-0005"


# The second system disagrees (M1-REQ-05) --------------------------------------


def test_some_studies_have_no_sample_record(projects, records):
    """Covers: M1-REQ-05b"""
    assert _case("sample-study-missing")
    studies = {p["parameterValues"]["DE:Study ID"] for p in projects}
    tracked = {
        r["study_ref"].strip().upper().replace("ST", "ST-").replace("--", "-") for r in records
    }
    missing = {s for s in studies if s not in tracked}
    assert len(missing) >= 3, missing


def test_some_sample_records_name_an_unknown_study(projects, records):
    """Covers: M1-REQ-05b"""
    assert _case("sample-unknown-study")
    studies = {p["parameterValues"]["DE:Study ID"] for p in projects}
    unknown = [
        r["record_id"]
        for r in records
        if r["study_ref"].strip().upper().replace("ST", "ST-").replace("--", "-") not in studies
    ]
    assert len(unknown) >= 2, unknown


def test_study_refs_need_normalizing_before_they_join(records):
    """Whitespace, case and a missing hyphen, so equality is not enough.

    Covers: M1-REQ-05b
    """
    assert _case("sample-ref-formatting")
    refs = [r["study_ref"] for r in records]
    assert any(r != r.strip() for r in refs), "no ref carries whitespace"
    assert any(r.strip() != r.strip().upper() for r in refs), "no ref is lower case"
    assert any("-" not in r for r in refs), "no ref is missing its hyphen"


# The mocks read what the generator wrote --------------------------------------


def test_the_mocks_parse_every_committed_record(fixtures: Path):
    """No rejected records in the fixtures as committed.

    The rejection path is tested with deliberately bad payloads in
    test_connector_contract.py; the committed data itself must be clean of
    unparseable records, because its mess is semantic rather than structural.

    Covers: M1-REQ-01c, M1-REQ-03a
    """
    portfolio = MockPortfolioSource(fixtures).fetch_portfolio()
    samples = MockSampleTracker(fixtures).fetch_samples()
    assert portfolio.rejected == ()
    assert samples.rejected == ()
    assert len(portfolio.projects) == STUDY_COUNT + 1
