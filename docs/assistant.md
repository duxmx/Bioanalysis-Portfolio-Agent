# The assistant

`bpa assistant` puts a question to a language model that can use this project's
eight read-only tools and nothing else. The decisions behind it are in
[ADR-0011](adr/0011-the-assistant-has-only-our-tools-and-writes-only-its-log.md).

The test suite covers everything around the model: what it is given, what stops it, and
what is recorded. How well two live models answered is in
[`evaluation.md`](evaluation.md).

## Running it

It needs the Claude Agent SDK and an API key from the
[Claude Console](https://platform.claude.com), and each question is billed to that
key.

```bash
pip install -r requirements-assistant.txt
export ANTHROPIC_API_KEY=...        # PowerShell: $env:ANTHROPIC_API_KEY = "..."
bpa standardize
bpa assistant "Which CRO needs a check-in, and why?"
bpa assistant                       # several questions in turn, with follow-ups
bpa assistant --brief               # a weekly oversight brief
```

On Claude Sonnet 5.6 a brief cost 0.14 USD, so it needs `--max-cost 0.50`.
[`sample-brief.md`](sample-brief.md) is that brief, with its errors marked.

The key is read from the environment only. A Claude login on the machine is not
used, so nothing is billed by surprise.

## What keeps it to the eight tools

The Claude Agent SDK is Claude Code as a library, and its options turned out not to
cover every tool: with certain variables set, it added control of the user's browser
(see [ADR-0011](adr/0011-the-assistant-has-only-our-tools-and-writes-only-its-log.md)).
So a hook refuses every other tool before it runs, and the list of tools is checked
before each question, in a session that never reaches the model. If the list is not
exactly the eight, nothing is asked and the command says which tools were wrong.

## Limits on each question

| Limit | Default | Change it with |
|---|---|---|
| Model responses | 10 | `--max-turns` |
| Cost, by the SDK's estimate | 0.10 USD | `--max-cost` |
| Length of one response | 8,000 tokens | |
| Time | 5 minutes | |

The cost is checked between responses, so a question can pass its limit by the cost
of one response. A question that hits a limit is reported as not answered, and the
command exits with an error.

## The query log

Every question adds one entry to `query_log` in the store: the question, model,
answer, how it ended, responses, cost, and each tool call with its arguments and
full result. Each call is one of:

| Status | Meaning |
|---|---|
| `answered` | The tool returned a result |
| `refused` | It was turned away with a reason, such as an unknown CRO |
| `failed` | Something broke |
| `no_result` | The session ended first |

```bash
python -c "import sqlite3; [print(*r) for r in sqlite3.connect('data/portfolio.db').execute('SELECT id, asked_at, ended, question FROM query_log')]"
```

The log is append-only. The connection that writes it can add an entry and change
nothing else, and the model has no access to it.

## Checking it without paying

```bash
python scripts/assistant_dry_check.py
```

This runs the real SDK and the real server against a scripted stand-in for the
Claude API on this machine. It checks the tools, the limits, follow-up questions
and the log, once with the environment as it is and once with the variables that
added the browser tools. It never calls a browser tool.

## What leaves the machine

The question, the prompt and the tool results go to the model's provider. The data
here is synthetic. The session runs in empty temporary folders, so it does not
describe this repository, but the folder's path can contain the name of the user's
account.

## Limits

- The prompt asks the model to use only the tools' numbers. Nothing forces it to,
  and [`evaluation.md`](evaluation.md) measures how often it does.
- A process that is killed outright writes no entry for the question it was on.
- Calls from another host, such as Claude Code, are not in the log.
