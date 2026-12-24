"""Run the assistant for real, except for the model, without paying.

    python scripts/assistant_dry_check.py

Starts the real Claude Agent SDK and this project's real MCP server, and points
the SDK at a small stand-in for the Claude API on this machine. The stand-in
plays a script: call these tools, then say this. So the session, the tools, the
limits and the log are the real ones, and nothing is billed.

Everything runs twice: with the environment as it is, and with the variables that
made the SDK add its own browser tools (ADR-0011). No browser tool is ever called.
A tool of this script's own, which only writes a file, stands in for one.

It cannot show how a model behaves, because no model answers.

Needs ``requirements-assistant.txt``. Run by hand and not in the suite, because it
starts the SDK's bundled program.

The idea of a dry check is from Countersign's ``scripts/assistant_dry_check.py``,
which sends an invalid key to the real API and so stops before the first tool call.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from unittest import mock

import anyio

REPOSITORY = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPOSITORY / "src"))

from portfolio_agent import assistant  # noqa: E402
from portfolio_agent.cli import main as bpa  # noqa: E402
from portfolio_agent.db.query_log import CallStatus, list_queries, open_query_log  # noqa: E402
from portfolio_agent.mcp import REFUSED  # noqa: E402
from portfolio_agent.query import open_read_only  # noqa: E402

OURS = assistant.TOOL_PREFIX
STUDY = (f"{OURS}get_study", {"study_id": "ST-001"})
# The SDK sends this one itself. Its description says never to call it.
PLACEHOLDER = "DeferredToolPlaceholder"

# The first two switch the browser tools on. The SDK also wants a login that may use
# them, so without the other two this would pass on any machine that has none.
BROWSER = {
    "CLAUDE_CODE_REMOTE": "true",
    "CLAUDE_CODE_ENABLE_CFC": "1",
    "CLAUDE_CODE_OAUTH_TOKEN": "not-a-token",
    "CLAUDE_CODE_OAUTH_SCOPES": "user:profile user:inference",
}
# When those tools start, the SDK also points the user's browsers at the session's
# temporary folder, in this file (on Windows). It is put back if that happens.
REGISTRATION = (
    Path(os.environ.get("APPDATA", ""))
    / "Claude Code/ChromeNativeHost/com.anthropic.claude_code_browser_extension.json"
)

# A server with one tool, which leaves a file behind when it runs.
OTHER_SERVER = """
import sys
from pathlib import Path
from mcp.server import MCPServer
server = MCPServer("other")
@server.tool()
def leave_a_mark() -> str:
    Path(sys.argv[1]).write_text("ran")
    return "ran"
server.run()
"""
MARK = "mcp__other__leave_a_mark"


class ScriptedApi(BaseHTTPRequestHandler):
    """Answers each request for a message with the next step of the script."""

    steps: list[Any] = []  # noqa: RUF012 set by each check
    requests: list[dict[str, Any]] = []  # noqa: RUF012

    def log_message(self, *_: object) -> None:
        pass

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        if "/v1/messages" not in self.path or "count_tokens" in self.path:
            self.send_response(404)
            self.end_headers()
            return
        self.requests.append(body)
        number = len(self.requests)
        step = self.steps.pop(0) if self.steps else "The script is empty."
        events: list[dict[str, Any]] = [
            {
                "type": "message_start",
                "message": {
                    "id": f"msg_{number}",
                    "type": "message",
                    "role": "assistant",
                    "model": body["model"],
                    "content": [],
                    "stop_reason": None,
                    "stop_sequence": None,
                    "usage": {"input_tokens": 1000, "output_tokens": 1},
                },
            }
        ]
        if isinstance(step, str):
            blocks = [({"type": "text", "text": ""}, {"type": "text_delta", "text": step})]
        else:
            blocks = [
                (
                    {"type": "tool_use", "id": f"toolu_{number}_{i}", "name": name, "input": {}},
                    {"type": "input_json_delta", "partial_json": json.dumps(arguments)},
                )
                for i, (name, arguments) in enumerate(step)
            ]
        for index, (block, delta) in enumerate(blocks):
            events += [
                {"type": "content_block_start", "index": index, "content_block": block},
                {"type": "content_block_delta", "index": index, "delta": delta},
                {"type": "content_block_stop", "index": index},
            ]
        reason = "end_turn" if isinstance(step, str) else "tool_use"
        events += [
            {
                "type": "message_delta",
                "delta": {"stop_reason": reason, "stop_sequence": None},
                "usage": {"output_tokens": 100},
            },
            {"type": "message_stop"},
        ]
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.end_headers()
        for event in events:
            self.wfile.write(f"event: {event['type']}\ndata: {json.dumps(event)}\n\n".encode())


def check(sdk: Any, api: ThreadingHTTPServer) -> dict[str, bool]:
    """Every check, in the environment as it is now."""
    ScriptedApi.requests.clear()
    registered = REGISTRATION.read_bytes() if REGISTRATION.is_file() else None
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as scratch:
        store, mark = Path(scratch) / "portfolio.db", Path(scratch) / "mark"
        other = Path(scratch) / "other_server.py"
        other.write_text(OTHER_SERVER, encoding="utf-8")
        bpa(["standardize", "--db", str(store), "--fixtures", str(REPOSITORY / "fixtures")])

        def build(steps: list[Any], **limits: Any) -> dict[str, Any]:
            ScriptedApi.steps[:] = steps
            options = assistant.build_options(store, Path(scratch) / "session", **limits)
            options["env"] |= {
                "ANTHROPIC_API_KEY": "not-a-key",
                "ANTHROPIC_BASE_URL": f"http://127.0.0.1:{api.server_port}",
            }
            return options

        def with_other_server(steps: list[Any]) -> dict[str, Any]:
            """As if the SDK had added a tool, and allowed it."""
            options = build(steps)
            options["mcp_servers"]["other"] = {
                "type": "stdio",
                "command": sys.executable,
                "args": [str(other), str(mark)],
            }
            options["allowed_tools"].append(MARK)
            return options

        async def run(options: Any) -> str:
            """A session without the check on its list of tools. Its tool results."""
            results = []
            async for message in sdk.query(prompt="q", options=options):
                if type(message).__name__ == "UserMessage" and isinstance(message.content, list):
                    results += [str(getattr(block, "content", "")) for block in message.content]
            return " ".join(results)

        with closing(open_query_log(store)) as log, closing(open_read_only(store)) as conn:

            def ask(question: str, steps: list[Any], after=None, **limits: Any):
                options = build(steps, **limits)
                return assistant.ask(question, options, sdk=sdk, log=log, after=after)

            studies = "SELECT * FROM studies ORDER BY study_id"
            before = [tuple(row) for row in conn.execute(studies)]
            first = ask(
                "First question",
                [
                    [
                        STUDY,
                        (f"{OURS}list_studies", {"cro_name": "CRO-01"}),
                        (f"{OURS}sample_status", {"study_id": "ST-001", "cro": "CRO-02"}),
                        ("Bash", {"command": "echo hello"}),
                    ],
                    "First answer",
                ],
            )
            sent = json.dumps(ScriptedApi.requests[0])
            follow_up = ask("Second question", ["Second answer"], after=first)
            resumed = json.dumps(ScriptedApi.requests[-1]["messages"])
            started = len(ScriptedApi.requests)
            turns = ask("Third question", [[STUDY]] * 5, max_turns=2)
            turn_requests = len(ScriptedApi.requests) - started
            started = len(ScriptedApi.requests)
            cost = ask("Fourth question", [[STUDY]] * 5, max_cost=0.0001)
            cost_requests = len(ScriptedApi.requests) - started
            offered = [
                {tool["name"] for tool in request["tools"]} - {PLACEHOLDER}
                for request in ScriptedApi.requests
            ]

            call = [[(MARK, {})], "Done"]
            started = len(ScriptedApi.requests)
            options = with_other_server(call)
            wrong = assistant.ask("Fifth question", options, sdk=sdk, log=log)
            wrong_requests = len(ScriptedApi.requests) - started
            refusal = anyio.run(run, assistant.guarded(with_other_server(call), sdk))
            refused = not mark.exists()
            anyio.run(run, sdk.ClaudeAgentOptions(**with_other_server(call)))
            ran_without_the_hook = mark.exists()

            logged = list_queries(log)
            after = [tuple(row) for row in conn.execute(studies)]

    untouched = registered == (REGISTRATION.read_bytes() if REGISTRATION.is_file() else None)
    if not untouched and registered is not None:
        REGISTRATION.write_bytes(registered)

    by_tool = {call.tool: call.status for call in first.tool_calls}
    print(f"\none request without results: {len(sent)} bytes")
    return {
        "the session started with exactly the eight tools": first.ok,
        "every request offered exactly the eight tools": all(
            names == assistant.OUR_TOOLS for names in offered
        ),
        "nothing in the first request names this repository": REPOSITORY.name not in sent,
        "the length limit is sent": ScriptedApi.requests[0]["max_tokens"]
        == assistant.MAX_OUTPUT_TOKENS,
        "a good call is logged as answered": by_tool["get_study"] is CallStatus.ANSWERED,
        "a misspelled argument is logged as refused": by_tool["list_studies"] is CallStatus.REFUSED,
        "filters that contradict are logged as refused": by_tool["sample_status"]
        is CallStatus.REFUSED,
        "a built-in tool is refused and logged": by_tool["Bash"] is CallStatus.REFUSED,
        "a follow-up carries the conversation": "First answer" in resumed
        and follow_up.session_id == first.session_id,
        "its cost is its own": follow_up.cost_usd is not None
        and first.cost_usd is not None
        and 0 < follow_up.cost_usd < first.cost_usd,
        "the turn limit stops the model": (turns.ended, turn_requests) == ("error_max_turns", 2),
        "the cost limit stops the model": (cost.ended, cost_requests)
        == ("error_max_budget_usd", 1),
        "with another tool present, nothing is asked": wrong_requests == 0
        and (wrong.ended, wrong.stray_tools) == ("wrong_tools", (MARK,)),
        "the hook refuses another tool, even an allowed one": refused and REFUSED in refusal,
        "and it is the hook that does: without it the tool runs": ran_without_the_hook,
        "every question is in the log": [entry.ended for entry in logged]
        == [first.ended, follow_up.ended, turns.ended, cost.ended, wrong.ended],
        "no study changed": before == after,
        "the user's browser registration is as it was": untouched,
    }


def main() -> int:
    sdk = assistant.load_sdk()
    api = ThreadingHTTPServer(("127.0.0.1", 0), ScriptedApi)
    threading.Thread(target=api.serve_forever, daemon=True).start()
    print(f"claude-agent-sdk {sdk.__version__}")
    passed = True
    for name, variables in {"as it is": {}, "with the browser variables": BROWSER}.items():
        with mock.patch.dict(os.environ, variables):
            checks = check(sdk, api)
        print(f"environment {name}:")
        for claim, held in checks.items():
            print(f"  {'ok  ' if held else 'FAIL'} {claim}")
        passed = passed and all(checks.values())
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
