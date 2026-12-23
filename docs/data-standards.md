# Data standards

What `bpa standardize` reports, and the change at the source that would
prevent it. Written for whoever owns the portfolio template and the sample
tracker.

Nothing below is corrected automatically. A value that cannot be mapped is
left empty, the original is kept, and a row in `quality_issues` names the
record ([ADR-0005](adr/0005-standardization-reports-what-it-cannot-map.md),
[ADR-0006](adr/0006-original-values-are-kept-beside-standardized-ones.md)).

The counts are from the synthetic fixtures, where the problems were planted.
They show what the check finds, not how common a problem is in real data.

## Five conventions that would prevent most of it

1. **Choose the CRO, phase, assay type and milestone name from a list.** Free
   text is why one CRO has three spellings.
2. **Require a study ID, unique across projects,** written `ST-` and three
   digits, in both systems.
3. **Require a completion date to mark work complete,** and refuse one that is
   in the future.
4. **Require planned start and end dates** before a study leaves planning, with
   the end on or after the start.
5. **Create the sample-tracker record from the portfolio record,** so neither
   system holds a study the other has not heard of.

## Every problem reported

| Problem | What it means | Convention | In the fixtures |
|---|---|---|---|
| `unmapped_value` | A CRO spelling, status, phase, assay type or milestone name with no agreed meaning | 1 | 1 |
| `missing_value` | A required field is empty | 1, 4 | 3 |
| `unusable_study_id` | The study ID is absent or not in the agreed form, so the record cannot be placed | 2 | 0 |
| `duplicate_study` | Two projects carry one study ID. The one with more milestones is kept, then the lower project ID | 2 | 1 |
| `duplicate_milestone` | One milestone ID appears twice. The first is kept | 2 | 0 |
| `duplicate_sample_record` | Two tracker records for one study. The first is kept | 2, 5 | 0 |
| `study_not_loaded` | A milestone whose project did not become a study | 2 | 0 |
| `complete_without_end_date` | Marked complete, with no completion date | 3 | 2 |
| `end_date_but_not_complete` | Has a completion date, but is not marked complete | 3 | 0 |
| `dated_after_snapshot` | Completed or shipped after the date the data describes | 3 | 0 |
| `start_after_first_milestone` | Starts after its first milestone was due to finish, so the date is probably another field's. The start is left empty | 4 | 1 |
| `end_before_start` | Planned to finish before it starts | 4 | 0 |
| `no_sample_record` | A study the tracker does not have | 5 | 3 |
| `unknown_study` | A tracker record for a study the portfolio does not have | 5 | 2 |
| `counts_out_of_order` | More samples received than expected, or analyzed than received | none: check at entry | 0 |
| `rejected_record` | The record could not be read at all, such as an unknown status code | none: check the export | 0 |

## Questions for the data owners

These need a decision, not a cleanup. Until there is one, the values are
reported as `unmapped_value`.

- **Is "complete, pending approval" or "complete, pending issues" complete?**
  (`CPA` and `CPI` on a milestone.) Saying yes flatters an on-time rate, and
  saying no does the reverse.
- **Does a study that is requested but not approved count in the portfolio?**
  (`REQ`, `APR`, `REJ` and `IDA` on a project.)
- **Which CRO is "N. Bay Bioanalytic Services LLC"?** It looks like one already
  in the table. A person who knows should add it to
  [`reference.py`](../src/portfolio_agent/standardize/reference.py), or
  confirm it is a different organization.
