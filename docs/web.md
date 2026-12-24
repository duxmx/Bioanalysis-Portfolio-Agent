# The web pages

```bash
bpa standardize
bpa web                 # then open http://127.0.0.1:8000
```

| Page | Shows |
|---|---|
| Overview | How each lab (CRO) is doing, what is likely to be late soon, what is overdue |
| Studies | Every study, with a search and a status filter, and each with its milestones, notes, forecasts and data problems |
| Data quality | Each value that was reported instead of guessed at |
| Question history | Every question asked here or on the command line |

**Ask the assistant** is a button on every page. It opens a panel over the page, which
stays open, with its conversation, as you move around. On a phone it fills the screen.
While an answer is on its way the panel says so. Each answer lists the lookups in the
data behind it.

Everything but the assistant works with no key and no network. It needs the setup in
[`assistant.md`](assistant.md), and each question is billed to your key: by default at
most about 0.10 USD a question, and 1.00 USD until the server is restarted
(`--max-cost`, `--max-total`). `--model` chooses the model. The pages are written for a
visitor and do not mention any of this. The terminal says it when the server starts, and
the cost of each question is in the query log.

The figures are the query layer's own. "Soon" on the overview is due within 60 days, and
more likely late than not.

## What keeps it safe

- Nothing can be changed. The pages read through the read-only connection, and the only
  thing written is the question log.
- The pages have one script, our own, and the browser is told to refuse any other. Text
  from the data or from a model stays text: no markup, link or picture.
- The server listens on your computer only, and takes a question only from its own page.

The reasons are in [ADR-0012](adr/0012-pages-have-no-scripts-and-the-demo-no-model.md)
and [ADR-0013](adr/0013-one-script-of-our-own-for-the-assistant-panel.md).

## The demo

<https://duxmx.github.io/Bioanalysis-Portfolio-Agent/> is written again from `main` on every change to it, by
`.github/workflows/demo.yml`.

`bpa demo FOLDER`, run in a clone of the repository, writes the pages as files for any
static host. Its assistant panel offers the 45 questions of the
[evaluation](evaluation.md) and shows the answers recorded from the default model. Another
page has all 90 answers of both models. Wrong ones are included and marked. The demo has
no form, no key and no model, and says that its answers are recorded.

## Limits

- One person and one conversation at a time. There are no accounts, so do not put it on a
  network.
- An answer appears when it is complete, not word by word.
- Without JavaScript the assistant is a page of its own, and studies cannot be filtered.
- Tables cannot be sorted.
