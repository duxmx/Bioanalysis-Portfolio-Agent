# ADR-0013: One script of our own, for the assistant panel

- **Status:** Accepted
- **Date:** 2026-12-24
- **Traces to:** CAP-03, CAP-06
- **Supersedes:** ADR-0012, where it says that pages have no JavaScript

## Context

ADR-0012 allowed no script, and accepted that a page could not show progress. The pages
are now meant for people who have never seen the project. They expect to ask a question
without leaving the page they are asking about, and to see that an answer is on its way.
Neither works without a script.

## Decision

- The pages load one script, `static/app.js`, written here, with no library and no build.
- The content security policy allows scripts from our own files only. Inline scripts and
  event handlers are still refused, so markup planted in the data or in an answer still
  cannot run.
- The script never builds markup from text. It moves elements the server has already
  escaped, and sets plain text.
- Everything still works without the script: the assistant is then a page of its own.

The rest of ADR-0012 stands, including that the public demo has no model.

## Consequences

- The policy is weaker than "no script at all". A hostile script would now have to be a
  file in our own static folder, where nothing from the data is ever written.
- The script can be tested only in a browser, which the test suite does not have.

## Enforced by

- `web/security.py`, which sets the policy; `tests/test_web.py` checks it, checks that
  pages load that one file and no other, and reads the script for calls that make markup.
- `tests/test_web_demo.py` checks the same of every page of the demo.

## Known gaps

What the script does is checked by hand in one browser.
