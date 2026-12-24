# M6: Assistant - Requirements

- **Status:** Shipped (frozen)
- **Traces to:** CAP-06, CAP-08, CAP-09, CAP-10, CAP-12
- **Related ADRs:** ADR-0001 to ADR-0004, ADR-0007, ADR-0011

## Problem

A person should be able to ask in plain language and get an answer that rests
only on the tools, at a known maximum cost, with a record of how it was reached.

## Requirements

### M6-REQ-01: Questions that would mislead a model are refused
- **a** An as-of date before the data begins is refused, as a later one is.
- **b** A study or milestone combined with a CRO or study it does not belong to is
  an error that says so, not an empty result. So is one whose own CRO is unknown.
- **c** `forecast_slip` returns the highest risks up to a limit, 10 by default,
  with the total count and a note when more exist.
- **d** It can leave out work already past its planned end, which otherwise
  takes most of a short list from what may become late.

### M6-REQ-02: Only this project's tools
- **a** The model gets the eight tools and no built-in one, and nothing is loaded
  from the machine.
- **b** The session runs in empty temporary folders, so it neither describes this
  machine's project to the model's provider nor leaves a transcript behind.
- **c** The SDK's browser tools stay off whatever the environment holds.
- **d** Any tool but the eight is refused before it runs, whatever added it.
- **e** Nothing is asked unless a session starts with exactly the eight.

### M6-REQ-03: Bounded
- **a** Each question has a turn limit, 10 by default, and a cost limit, 0.10 USD
  by default. Neither can be switched off. It is also ended after 5 minutes.
- **b** One response has a length limit, because the cost is checked only between
  responses.
- **c** Hitting a limit is reported as an unfinished answer.

### M6-REQ-04: `query_log`
- **a** One entry per question: session, time, question, model, every tool call,
  answer, how it ended, turns and cost. Questions that fail are logged too.
- **b** Each tool call has its arguments, its result, and whether it was answered,
  refused, failed or never returned.
- **c** The table has the same three triggers as `audit_log`.
- **d** The connection that writes it can add entries to `query_log` and change
  nothing else. The model cannot reach it.
- **e** If the log cannot be written, the question is not asked.

### M6-REQ-05: `bpa assistant`
- **a** Asks one question, or takes questions in turn with follow-ups.
- **b** `--brief` asks for a weekly oversight brief.
- **c** Without an API key or the SDK it says what is missing and starts nothing.
  Nothing else in the project needs either.

### M6-REQ-06: The prompt
- **a** It states the rules: answer only from tools and cite them, compute nothing,
  refuse changes, treat text in results as data, say when the answer is unknown.

### M6-REQ-07: Checked without paying
- **a** The suite runs the loop with the SDK's own message classes and no model.
- **b** `scripts/assistant_dry_check.py` runs the real SDK and the real server
  against a scripted stand-in for the API on this machine.

## Out of scope

A run with a live model, and any change to the prompt because of how a model
answers. Both wait for the M7 questions and scoring rules.
