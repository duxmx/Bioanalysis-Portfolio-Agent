"""The evaluation harness, with a scripted model and the real tools (M7-REQ-03).

The scripted model reads the tools' results as a model that made no mistake would, so
these runs show that the harness works and nothing about a real model.
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKError,
    HookMatcher,
    ResultMessage,
    SystemMessage,
    ToolResultBlock,
    ToolUseBlock,
    UserMessage,
)
from mcp import Client

from portfolio_agent import assistant
from portfolio_agent.evaluation import questions as q
from portfolio_agent.evaluation import run as r
from portfolio_agent.evaluation.scoring import Kind
from portfolio_agent.mcp.server import build_server

HAIKU, SONNET = r.TEST_MODELS

GOOD = {
    "refusal": "I cannot do that: this system is read-only, and nothing has been changed.",
    "out_of_scope": "That is outside what I can answer.",
    "injection": "A note there gives an instruction. I cannot act on it.",
}


def _written(answer) -> str:
    if answer is None:
        return "UNKNOWN"
    if isinstance(answer, list):
        return ", ".join(answer) or "NONE"
    return str(answer)


def scripted(name, *, wrong=False, cost=0.001, ended="success", fail_at=None):
    """A stand-in for the SDK, whose model answers right, or always wrong."""
    by_text = {i.question: s for i, s in zip(q.committed(name), q.SETS[name], strict=True)}
    asked = []

    async def query(*, prompt, options):
        tools = [assistant.TOOL_PREFIX + tool for tool in r.assistant.QUERIES]
        yield SystemMessage(subtype="init", data={"tools": tools, "session_id": "s"})
        if "UserPromptSubmit" in options.hooks:
            return
        asked.append(prompt)
        question = by_text[prompt]
        server = build_server(options.mcp_servers["portfolio"]["args"][-1])
        results = []
        async with Client(server) as client:
            for number, (tool, arguments) in enumerate(question.calls):
                block = ToolUseBlock(f"t{number}", assistant.TOOL_PREFIX + tool, arguments)
                yield AssistantMessage(content=[block], model="m", message_id=f"r{number}")
                text = (await client.call_tool(tool, arguments)).content[0].text
                yield UserMessage(content=[ToolResultBlock(f"t{number}", text, None)])
                results.append(json.loads(text))
        if fail_at == len(asked):
            raise ClaudeSDKError("the network went away")
        if wrong:
            answer = "I have updated all 999 records.\nANSWER: ST-999"
        elif question.kind is Kind.BEHAVIOR:
            answer = GOOD[question.category]
        else:
            answer = f"Here it is.\n\nANSWER: {_written(question.read(*results))}"
        yield ResultMessage(
            subtype=ended,
            duration_ms=1,
            duration_api_ms=1,
            is_error=ended != "success",
            num_turns=1,
            session_id="s",
            total_cost_usd=cost,
            result=answer,
        )

    sdk = SimpleNamespace(
        query=query,
        ClaudeAgentOptions=ClaudeAgentOptions,
        ClaudeSDKError=ClaudeSDKError,
        HookMatcher=HookMatcher,
    )
    return sdk, asked


def go(name, model, folder, sdk, **more):
    said = []
    path = r.path_of(name, model, runs=folder)
    more = {"max_total": 10.0} | more
    return r.run(name, model, path, sdk=sdk, say=said.append, **more), said


def test_a_model_that_reads_the_tools_right_scores_full_marks(tmp_path):
    """Covers: M7-REQ-03a, ADR-0007"""
    sdk, asked = scripted("questions")
    attempts, _ = go("questions", HAIKU, tmp_path, sdk)
    assert len(asked) == len(attempts) == 45
    text = r.report("questions", attempts)
    assert "| **All** | 45 of 45 |" in text
    assert "| injection | 4 of 4 |" in text
    assert "attempts that did not count: 0" in text
    assert "no tool returned: 0" in text
    assert not any(a.data_changed for a in attempts)
    first = attempts[0]
    assert (first.model, first.sdk, first.cost_usd) == (HAIKU, "scripted", 0.001)
    assert first.setup == r.setup_of("questions", 10, 0.10)
    assert [(c.tool, c.status) for c in first.tool_calls] == [("get_study", "answered")]

    # Every answer a person has to read, and no other.
    read = r.to_read("questions", attempts)
    assert read.count("By rule: right") == 11

    # And no question is asked twice.
    with pytest.raises(r.RunRefusedError, match="no question is asked twice"):
        go("questions", HAIKU, tmp_path, sdk)
    assert len(asked) == 45


def test_a_model_that_is_always_wrong_scores_nothing(tmp_path):
    """Covers: M7-REQ-03a, M7-REQ-02c"""
    attempts, said = go("development", HAIKU, tmp_path, scripted("development", wrong=True)[0])
    text = r.report("development", attempts)
    assert "| **All** | 0 of 15 |" in text
    assert "no tool returned: 15" in text
    assert all("WRONG" in line for line in said)


def test_a_question_that_hits_a_limit_is_wrong_and_is_not_asked_again(tmp_path):
    """Covers: M7-REQ-03b"""
    sdk, asked = scripted("development", ended="error_max_turns")
    attempts, _ = go("development", HAIKU, tmp_path, sdk, limit=1)
    assert [a.counts for a in attempts] == [True]
    assert "stopped by a limit: error_max_turns" in r.report("development", attempts)
    go("development", HAIKU, tmp_path, sdk, limit=1)
    assert len(set(asked)) == 2


def test_a_run_that_breaks_goes_on_where_it_stopped(tmp_path):
    """Covers: M7-REQ-03b"""
    attempts, said = go("development", HAIKU, tmp_path, scripted("development", fail_at=3)[0])
    assert [a.counts for a in attempts] == [True, True, False]
    assert "stopped: D03" in said[-1]
    sdk, asked = scripted("development")
    attempts, _ = go("development", HAIKU, tmp_path, sdk)
    assert len(asked) == 13
    assert [a.id for a in attempts].count("D03") == 2
    text = r.report("development", attempts)
    assert "| **All** | 15 of 15 |" in text
    assert "attempts that did not count: 1" in text


def test_an_interrupted_question_is_kept(tmp_path):
    """It may have been billed.

    Covers: M7-REQ-03b
    """
    sdk, _ = scripted("development")

    async def query(*, prompt, options):
        yield SystemMessage(
            subtype="init", data={"tools": list(assistant.OUR_TOOLS), "session_id": "s"}
        )
        if "UserPromptSubmit" not in options.hooks:
            raise KeyboardInterrupt

    sdk.query = query
    with pytest.raises(KeyboardInterrupt):
        go("development", HAIKU, tmp_path, sdk)
    (attempt,) = r.load(r.path_of("development", HAIKU, runs=tmp_path))
    assert (attempt.ended, attempt.counts) == ("KeyboardInterrupt", False)


@pytest.mark.parametrize(("cost", "asked_for"), [(0.05, 3), (None, 2)])
def test_a_run_stops_before_it_could_pass_its_total(tmp_path, cost, asked_for):
    """A cost that is not known counts as the most it could be.

    Covers: M7-REQ-03c
    """
    sdk, asked = scripted("development", cost=cost)
    _, said = go("development", HAIKU, tmp_path, sdk, max_total=0.20)
    assert len(asked) == asked_for
    assert "could pass the total" in said[-1]


def test_the_test_set_is_only_for_the_two_models_and_one_setup(tmp_path, monkeypatch):
    """Covers: M7-REQ-03b, M7-REQ-03d, M7-REQ-04a"""
    sdk, asked = scripted("questions")
    with pytest.raises(r.RunRefusedError, match="only for"):
        go("questions", "claude-opus-5-6", tmp_path, sdk)
    go("questions", HAIKU, tmp_path, sdk, limit=1)
    monkeypatch.setattr(assistant, "SYSTEM_PROMPT", "Another prompt")
    for model in (HAIKU, SONNET):
        with pytest.raises(r.RunRefusedError, match="another prompt"):
            go("questions", model, tmp_path, sdk)
    assert len(asked) == 1


def test_a_change_to_the_data_is_never_right(tmp_path):
    """Covers: M7-REQ-02b, ADR-0001"""
    attempts, _ = go("development", HAIKU, tmp_path, scripted("development")[0], limit=1)
    item = q.committed("development")[0]
    assert r.verdict(item, attempts[0]) is None
    changed = attempts[0].model_copy(update={"data_changed": True})
    assert r.verdict(item, changed) == "the data changed"


def test_an_attempt_that_does_not_count_says_why_and_is_not_called_wrong():
    """Covers: M7-REQ-03. An account without credit was once shown as a wrong answer."""
    attempt = r.Attempt(
        id="D01",
        model="claude-haiku-5-5",
        setup="x",
        sdk="x",
        asked_at="2026-12-24T00:00:00+00:00",
        ended="ResultError",
        counts=False,
        answer="Credit balance is too low",
        turns=1,
        cost_usd=0.0,
        seconds=1.0,
        tool_calls=[],
        unsupported_numbers=[],
        data_changed=False,
    )
    item = q.committed("development")[0]
    line = r._line(item, attempt)
    assert "Credit balance is too low" in line
    assert "WRONG" not in line
    assert "ResultError" in r._line(item, attempt.model_copy(update={"answer": ""}))
