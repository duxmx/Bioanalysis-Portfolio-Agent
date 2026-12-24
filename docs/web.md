# The web pages

```bash
bpa standardize
bpa web                 # then open http://127.0.0.1:8000
```

| Page | Shows |
|---|---|
| Overview | How each CRO is doing, what is likely to be late soon, what is overdue |
| Studies | Every study, each with its milestones, notes, forecasts and data problems |
| Data problems | Each value that was reported instead of guessed at |
| Ask | The assistant, with the calls to the data behind each answer |
| Question log | Every question asked here or on the command line |

Every page but Ask works with no key and no network. Ask needs the setup in
[`assistant.md`](assistant.md), and each question is billed to your key: by default at
most about 0.10 USD a question, and 1.00 USD until the server is restarted
(`--max-cost`, `--max-total`). `--model` chooses the model.

The figures are the query layer's own. "Soon" on the overview is due within 60 days, and
more likely late than not.

## What keeps it safe

- Nothing can be changed. The pages read through the read-only connection, and the only
  thing written is the question log.
- There is no JavaScript, and the browser is told to refuse all of it. Text from the data
  or from a model stays text: no markup, link or picture.
- The server listens on your computer only, and takes a question only from its own page.

The reasons are in [ADR-0012](adr/0012-pages-have-no-scripts-and-the-demo-no-model.md).

## The demo

`bpa demo FOLDER`, run in a clone of the repository, writes the pages as files for any
static host. In place of Ask it has all 90 recorded answers of the
[evaluation](evaluation.md), wrong ones included. It has no form, no key and no model.

## Limits

- One person and one conversation at a time. There are no accounts, so do not put it on a
  network.
- An answer appears when it is complete, and the page shows no progress before that.
- Tables cannot be sorted or filtered.
