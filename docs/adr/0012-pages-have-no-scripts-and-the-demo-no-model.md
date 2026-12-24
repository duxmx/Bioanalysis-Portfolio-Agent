# ADR-0012: Pages have no scripts, and the public demo has no model

- **Status:** Accepted; the ban on scripts is superseded by ADR-0013
- **Date:** 2026-12-24

## Context

The front end shows two kinds of text that nobody here wrote: notes typed into the
source systems, and a model's answers. The data already holds a planted instruction
(ADR-0003), and the same place could hold markup. Asking the model a question costs
money, and a link that a reviewer can open is worth having.

## Decision

- Pages are rendered on the server and have no JavaScript. The content security policy
  allows no script at all.
- The server with the chat listens on the user's own computer only. A question is
  accepted only from its own page.
- The public demo is a folder of files. It has the portfolio pages and recorded answers,
  no form, no key and no model, and says that the answers are recorded.

## Consequences

- An answer appears when it is complete, not word by word. The page cannot show progress.
- Tables cannot be sorted in the page.
- Anyone can open the demo at no cost and no risk to a key, and nobody can ask it
  anything new.

## Enforced by

- `web/security.py` and `web/views.py`; `tests/test_web.py` plants markup in the data and
  in answers, and posts questions from another site.
- `web/demo.py`; `tests/test_web_demo.py` reads every page of the demo for scripts, forms,
  dead links and a key.

## Known gaps

A static host sets its own headers. The demo carries its policy in each page instead,
where a browser ignores the part that forbids framing.
