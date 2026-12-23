# What the Workfront shape is based on

The mock portfolio connector (M1) is shaped from Adobe Workfront's object
model so a real connector could replace it later. This records what was
verified, how, and what was not, because the README claims the mock is
Workfront-shaped and that claim should be checkable.

**There is no live Workfront instance anywhere in this project.** Nothing here
was read from a customer tenant. The source below is Adobe's public API
metadata, which describes the schema and holds no customer data.

## How it was verified

Adobe's API Explorer renders its object list from a public, unauthenticated
metadata endpoint:

```
GET https://api-cl01.my.workfront.com/attask/api/v21.0/<objcode>/metadata
```

That endpoint returns the field list, each field's type, and the enumerated
values of fields like `status`. The tables below were read from it on
2026-12-23, API version 21.0.

Checked first and found insufficient: the Experience League API pages give the
request syntax but no field lists, and the status pages give display names
without codes. Three documentation URLs for the object pages returned 404, and
the Explorer page itself is an Angular template that fetches its data at
runtime, so fetching its HTML returns only placeholders. The metadata endpoint
is what the Explorer itself calls.

The suite does not call this endpoint. Tests use committed fixtures and no
network (ADR-0007); this document is the record, not a live check.

## Project (PROJ), 179 fields

| Object | Field | Type | Enumerated values |
|---|---|---|---|
| `PROJ` | `ID` | string | |
| `PROJ` | `name` | string | |
| `PROJ` | `status` | string | CUR, ONH, PLN, CPL, DED, REQ, APR, REJ, IDA |
| `PROJ` | `plannedStartDate` | dateTime | |
| `PROJ` | `plannedCompletionDate` | dateTime | |
| `PROJ` | `actualCompletionDate` | dateTime | |
| `PROJ` | `actualStartDate` | dateTime | |
| `PROJ` | `percentComplete` | double | |
| `PROJ` | `portfolioID` | string | |
| `PROJ` | `programID` | string | |
| `PROJ` | `ownerID` | string | |
| `PROJ` | `categoryID` | string | |
| `PROJ` | `description` | string | |

Project status values, with their labels: `CUR` Current, `ONH` On Hold, `PLN`
Planning, `CPL` Complete, `DED` Dead, `REQ` Requested, `APR` Approved, `REJ`
Rejected, `IDA` Idea. Adobe's documentation describes the last four as set by
the system during project-request approval, so the generator uses the first
five.

## Task (TASK), 166 fields

| Object | Field | Type | Enumerated values |
|---|---|---|---|
| `TASK` | `ID` | string | |
| `TASK` | `name` | string | |
| `TASK` | `status` | string | NEW, INP, CPL, CPA, CPI |
| `TASK` | `projectID` | string | |
| `TASK` | `plannedStartDate` | dateTime | |
| `TASK` | `plannedCompletionDate` | dateTime | |
| `TASK` | `actualCompletionDate` | dateTime | |
| `TASK` | `percentComplete` | double | |
| `TASK` | `milestoneID` | string | |
| `TASK` | `durationMinutes` | int | |
| `TASK` | `parentID` | string | |

Task status values: `NEW` New, `INP` In Progress, `CPL` Complete, `CPA`
Complete - Pending Approval, `CPI` Complete - Pending Issues.

Note that `CPL` means Complete on both objects, but the two enums are
otherwise unrelated: a project is never `INP` and a task is never `ONH`. The
standardization layer maps each separately (M2).

## Portfolio (PORT) and Program (PRGM)

Both carry `ID` and `name`. A program links upward through `portfolioID`, and
a project names both directly through `portfolioID` and `programID`, so a
study can be grouped by either without walking the hierarchy.

The object code for a program is **`PRGM`**, not `PROG`.

## Custom form fields: what was confirmed, and what was not

Workfront models custom data as three objects: a **Category** (`CTGY`) is a
custom form, a **Parameter** (`PARAM`) is a field on it, and a
**CategoryParameter** (`CTGYPA`) joins them. A project points at its form
through `categoryID`, and `PARAM` carries `name`, `label`, `displayType` and a
`dataType` enumerated as DATE, DTTM, NMBR, CURC, DRTN, TEXT, RICH, HTML,
WIDGET.

**Not confirmed, and inferred for the mock:**

- `parameterValues` as the key holding custom values in a response. It is not
  a field, reference or collection in the `PROJ` metadata. It appears to be a
  runtime construct rather than part of the schema, and no page read here
  shows a response containing it.
- `DE:<field name>` as the key format, for example `DE:Study ID`. Adobe's API
  basics page confirms only that the `fields=` request parameter accepts a
  `DE:` prefix to request custom data. The shape of what comes back was not
  confirmed.

The mock uses `parameterValues` with `DE:`-prefixed keys because that is the
widely described convention and it exercises the same standardization problem
either way. **Treat it as the project's assumption, not as verified Workfront
behavior.** A real connector would confirm it against one live response, and
only the connector would change: the canonical schema downstream does not
depend on it.

## Request syntax

Confirmed from Adobe's API basics page:

- Path template `/attask/api/<version>/`, with versions 15.0 to 22.0 listed in
  the Explorer. This project reads version 21.0.
- Search is `GET /attask/api/<version>/<objcode>/search`, with the documented
  examples using the lower-case path segments `project` and `task`.
- Filters are name/value pairs, case-sensitive, for example `status=CUR`.
- Comparison uses a `_Mod` suffix (`percentComplete_Mod=lt`) and ranges a
  `_Range` suffix.
- Field selection uses `fields=` with a comma-separated, case-sensitive list,
  and nested fields use a colon (`fields=owner:title`).
- A successful response carries a `data` attribute and a failed one an `error`
  attribute.
- Authentication prefers a `SessionID` header. **Not used here:** this project
  has no live connector and needs no credential (ADR-0007).

## What a real connector would have to settle

1. The custom-field response shape, above.
2. Authentication and session lifetime.
3. Result limits. The documentation mentions a failure above 2,000 results,
   so a real connector pages rather than fetching a portfolio at once.
4. Which status values a given tenant actually uses, since Workfront allows
   custom statuses beyond the built-in enumerations recorded here.
