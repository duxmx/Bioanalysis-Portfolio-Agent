# M8: Web front end - Design

## Approach

```
src/portfolio_agent/web/
  app.py        routes; asks the query layer, renders, passes a question to assistant.ask
  chat.py       the one conversation, its lock and its spending limit
  views.py      wording and formatting, with no database
  security.py   headers, host, same origin, form size
  static/app.js the assistant panel, and the filter on the list of studies
  demo.py       the same templates written to files, with the recorded answers
  templates/, static/
```

`bpa web` serves it on 127.0.0.1. `bpa demo FOLDER` writes the demo.

`security.py` and the page setup are adapted from Countersign's `web/`. Its sign-in,
sessions, roles and decision forms have no counterpart here: there is one user, on
their own computer, and nothing to decide.

## Decisions

- **Rendered on the server, with one small script** (ADR-0013). The browser refuses every
  other, so text in the data that slips past escaping still cannot run.
- **The panel shows the assistant's own page.** The script fetches that page and moves its
  conversation into the panel, so there is one set of templates, and with no script the
  same button simply opens the page.
- **An answer has an address.** The form is posted, the question is asked, and the browser
  is sent to a page that reads the answer back from the query log. Reloading does not ask
  again, and what is shown is what was recorded.
- **Models write Markdown,** so answers are rendered with `markdown-it-py`, with raw HTML,
  links and images switched off.
- **The demo and the server share their templates.** A second version would drift.
- **The wrong answers are in the demo.** A selection of good ones would misrepresent the
  evaluation.

## Alternatives considered

| Option | Why not |
|---|---|
| A JavaScript framework | A build, a second language and scripts to defend, for pages that show tables |
| Streamlit | Quick, but the page, its scripts and its headers are not ours to control |
| Streaming the answer | Answers took 5 seconds in the middle of the test runs. A sign that it is working is enough |
| A pretend delay in the demo | The answers are recorded, and a wait would suggest that they are not |
| A public live chat | Strangers would spend the author's money |
