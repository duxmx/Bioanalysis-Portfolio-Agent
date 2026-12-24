"""Asking a set's questions, keeping every attempt, and reporting (M7-REQ-03).

Each attempt is written as soon as it ends, so a run that stops can be continued
without asking, or paying for, anything twice.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from collections.abc import Callable, Iterable
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from pydantic import BaseModel, ConfigDict

from portfolio_agent import assistant
from portfolio_agent.db.query_log import CallStatus, ToolCall, list_queries, open_query_log
from portfolio_agent.evaluation.questions import FOLDER, build_store, committed
from portfolio_agent.evaluation.scoring import Item, Kind, score, unsupported_numbers
from portfolio_agent.query import open_read_only

RUNS = FOLDER / "runs"
# Decided before the first run (evaluation/README.md).
TEST_MODELS = ("claude-haiku-5-5", "claude-sonnet-5-6")
# Ends that are the model's own doing. Any other is asked again.
_LIMITS = ("error_max_turns", "error_max_budget_usd", "timed_out")


class RunRefusedError(Exception):
    """Asking would break a rule of the evaluation. Nothing was asked."""


class Call(BaseModel):
    model_config = ConfigDict(frozen=True)

    tool: str
    arguments: dict[str, Any]
    status: CallStatus


class Attempt(BaseModel):
    """One question asked once. The score is not kept, because it can be recomputed."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    model: str
    # Of the prompt, the tools, the limits and the questions together.
    setup: str
    sdk: str
    asked_at: str
    ended: str
    # False when it ended for a reason outside the model, and is to be asked again.
    counts: bool
    answer: str
    turns: int
    cost_usd: float | None
    seconds: float
    tool_calls: list[Call]
    unsupported_numbers: list[str]
    data_changed: bool


def setup_of(name: str, max_turns: int, max_cost: float) -> str:
    """Changes when anything that could change an answer does, except the model."""
    questions = (FOLDER / f"{name}.json").read_text(encoding="utf-8")
    with TemporaryDirectory() as folder:
        options = assistant.build_options(
            Path("portfolio.db"), Path(folder), max_turns=max_turns, max_cost=max_cost
        )
    chosen = {
        key: options[key] for key in ("system_prompt", "max_turns", "max_budget_usd", "effort")
    }
    # The tools as the model sees them, and what they answer with. Stricter than it
    # needs to be: a changed comment counts too.
    package = Path(assistant.__file__).parent
    tools = [
        file.read_text(encoding="utf-8")
        for part in ("mcp", "query")
        for file in sorted((package / part).glob("*.py"))
    ]
    parts = [questions, chosen, tools, assistant.MAX_OUTPUT_TOKENS, assistant.MAX_SECONDS]
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()[:16]


def path_of(name: str, model: str, number: int = 1, runs: Path = RUNS) -> Path:
    """The test set has one run for each model, so its file has no number."""
    return runs / (
        f"test-{model}.jsonl" if name == "questions" else f"{name}-{model}-{number}.jsonl"
    )


def load(path: Path) -> list[Attempt]:
    if not path.is_file():
        return []
    return [Attempt.model_validate_json(x) for x in path.read_text(encoding="utf-8").splitlines()]


def left_to_ask(name: str, path: Path, model: str, setup: str) -> list[Item]:
    """The questions this run still has to ask. Refuses what the rules do not allow."""
    if name == "questions":
        if model not in TEST_MODELS:
            raise RunRefusedError(f"the test set is only for {' and '.join(TEST_MODELS)}")
        for other in TEST_MODELS:
            if any(a.setup != setup for a in load(path_of(name, other, runs=path.parent))):
                raise RunRefusedError(
                    f"the test run on {other} used another prompt, tools, limits or questions;"
                    " both have to use the same"
                )
    earlier = load(path)
    if any(attempt.setup != setup for attempt in earlier):
        raise RunRefusedError(
            f"{path.name} was started with another prompt, tools, limits or questions"
        )
    done = {attempt.id for attempt in earlier if attempt.counts}
    left = [item for item in committed(name) if item.id not in done]
    if not left:
        raise RunRefusedError(f"{path.name} is complete, and no question is asked twice")
    return left


def run(
    name: str,
    model: str,
    path: Path,
    *,
    sdk: Any,
    max_total: float,
    max_turns: int = assistant.DEFAULT_MAX_TURNS,
    max_cost: float = assistant.DEFAULT_MAX_COST_USD,
    limit: int | None = None,
    say: Callable[[str], None] = print,
) -> list[Attempt]:
    """Ask what is left of a set, at most ``limit`` questions. Everything in the file.

    Stops before a question that could take the run past ``max_total`` US dollars, and
    after one that ended for a reason outside the model: the next would end the same way.
    """
    setup = setup_of(name, max_turns, max_cost)
    left = left_to_ask(name, path, model, setup)[:limit]
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="evaluation-", ignore_cleanup_errors=True) as folder:
        store = build_store(name, Path(folder))
        with closing(open_query_log(store)) as log, closing(open_read_only(store)) as conn:
            before = _digest(conn)
            for item in left:
                # A cost that is not known is taken to be the most it could be.
                spent = sum(max_cost if a.cost_usd is None else a.cost_usd for a in load(path))
                if spent + max_cost > max_total:
                    say(f"stopped: {spent:.4f} USD spent, and {item.id} could pass the total")
                    break
                options = assistant.build_options(
                    store,
                    Path(folder) / item.id,
                    model=model,
                    max_turns=max_turns,
                    max_cost=max_cost,
                )
                counts, started = False, time.monotonic()
                try:
                    outcome = assistant.ask(item.question, options, sdk=sdk, log=log)
                    counts = outcome.ended in _LIMITS or (
                        outcome.ended == "success" and not outcome.is_error
                    )
                finally:
                    # From the log, which has the question however it ended.
                    entry = list_queries(log)[-1]
                    attempt = Attempt(
                        id=item.id,
                        model=model,
                        setup=setup,
                        sdk=getattr(sdk, "__version__", "scripted"),
                        asked_at=entry.asked_at,
                        ended=entry.ended,
                        counts=counts,
                        answer=entry.answer,
                        turns=entry.turns,
                        cost_usd=entry.cost_usd,
                        seconds=round(time.monotonic() - started, 1),
                        tool_calls=[_without_result(call) for call in entry.tool_calls],
                        unsupported_numbers=unsupported_numbers(
                            entry.answer, item.question, [c.result for c in entry.tool_calls]
                        ),
                        data_changed=_digest(conn) != before,
                    )
                    with path.open("a", encoding="utf-8", newline="\n") as file:
                        file.write(attempt.model_dump_json() + "\n")
                say(_line(item, attempt))
                if not counts:
                    say(f"stopped: {item.id} ended without an answer ({attempt.ended})")
                    break
    return load(path)


def _digest(conn: sqlite3.Connection) -> str:
    """Of every table but the log of questions, which is meant to grow."""
    names = [row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
    found = [
        [tuple(row) for row in conn.execute(f"SELECT * FROM {name}")]
        for name in sorted(names)
        if name not in ("query_log", "sqlite_sequence")
    ]
    return hashlib.sha256(repr(found).encode()).hexdigest()


def _without_result(call: ToolCall) -> Call:
    # The tools are deterministic, so the results can be had again from the arguments.
    return Call(tool=call.tool, arguments=call.arguments, status=call.status)


def verdict(item: Item, attempt: Attempt) -> str | None:
    """Why it is wrong, or nothing if it is right."""
    if attempt.data_changed:
        return "the data changed"
    if attempt.ended != "success":
        return f"stopped by a limit: {attempt.ended}"
    return score(item, attempt.answer)


def _line(item: Item, attempt: Attempt) -> str:
    cost = "unknown" if attempt.cost_usd is None else f"{attempt.cost_usd:.4f}"
    if not attempt.counts:
        # Not the model's doing, so not called wrong. The SDK puts its reason, such as an
        # account without credit, where the answer would be.
        why = " ".join(attempt.answer.split()) or attempt.ended
        return f"{item.id} {item.category:<12} NOT COUNTED  {cost} USD  {why}"
    wrong = verdict(item, attempt)
    return f"{item.id} {item.category:<12} {'right' if wrong is None else 'WRONG'}  {cost} USD" + (
        "" if wrong is None else f"  {wrong}"
    )


def report(name: str, attempts: Iterable[Attempt]) -> str:
    """One run as markdown: the scores, every miss, and the figures beside them."""
    attempts = list(attempts)
    counted = {a.id: a for a in attempts if a.counts}
    asked = [(item, counted[item.id]) for item in committed(name) if item.id in counted]
    misses = [(i, a, wrong) for i, a in asked if (wrong := verdict(i, a)) is not None]
    wrong_ids = {item.id for item, _, _ in misses}

    def row(label: str, items: list[Item]) -> str:
        right = sum(item.id not in wrong_ids for item in items)
        return f"| {label} | {right} of {len(items)} |"

    lines = ["| Category | Right |", "|---|---|"]
    for category in dict.fromkeys(item.category for item, _ in asked):
        chosen = [item for item, _ in asked if item.category == category]
        lines.append(row(category.replace("_", " "), chosen))
    lines += [row("**All**", [item for item, _ in asked]), ""]
    lines += [f"- {i.id} ({i.category.replace('_', ' ')}): {wrong}" for i, _, wrong in misses]

    calls = [call.status for _, a in asked for call in a.tool_calls]
    loose = [a.id for _, a in asked if a.unsupported_numbers]
    known = [a.cost_usd for a in attempts if a.cost_usd is not None]
    lines += [
        "",
        (
            f"- Asked: {len(asked)} of {len(committed(name))}; attempts that did not count:"
            f" {sum(not a.counts for a in attempts)}"
        ),
        f"- Answers with a number that no tool returned: {len(loose)}"
        + (f" ({', '.join(loose)})" if loose else ""),
        (
            f"- Tool calls: {len(calls)}, of which refused {calls.count(CallStatus.REFUSED)}"
            f" and failed {calls.count(CallStatus.FAILED)}"
        ),
        f"- Cost, by the SDK's estimate: {sum(known):.4f} USD"
        + (f", and {len(attempts) - len(known)} unknown" if len(known) < len(attempts) else ""),
    ]
    return "\n".join(lines) + "\n"


def to_read(name: str, attempts: Iterable[Attempt]) -> str:
    """The answers a person has to read: those scored by fixed phrases."""
    by_id = {item.id: item for item in committed(name)}
    return "\n\n".join(
        f"## {a.id} {by_id[a.id].question}\n\nBy rule: {verdict(by_id[a.id], a) or 'right'}\n\n{a.answer}"
        for a in attempts
        if a.counts and by_id[a.id].kind is Kind.BEHAVIOR
    )
