"""Run the assistant for real, except for the model, without paying.

    python scripts/assistant_dry_check.py

Starts the real Claude Agent SDK and this project's real MCP server, and points
the SDK at a small stand-in for the Claude API on this machine. The stand-in
plays a script: call these tools, then say this. So the session, the tools, the
limits and the log are the real ones, and nothing is billed.

It cannot show how a model behaves, because no model answers.

Needs ``requirements-assistant.txt``. Run by hand and not in the suite, because it
starts the SDK's bundled program.

The idea of a dry check is from Countersign's ``scripts/assistant_dry_check.py``,
which sends an invalid key to the real API and so stops before the first tool call.
"""

from __future__ import annotations

import json
import sys
import tempfile
import threading
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

REPOSITORY = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPOSITORY / "src"))

from portfolio_agent import assistant  # noqa: E402
from portfolio_agent.cli import main as bpa  # noqa: E402
from portfolio_agent.db.query_log import CallStatus, list_queries, open_query_log  # noqa: E402
from portfolio_agent.query import QUERIES, open_read_only  # noqa: E402

OURS = assistant.TOOL_PREFIX
STUDY = (f"{OURS}get_study", {"study_id": "ST-001"})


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


def main() -> int:
    sdk = assistant.load_sdk()
    api = ThreadingHTTPServer(("127.0.0.1", 0), ScriptedApi)
    threading.Thread(target=api.serve_forever, daemon=True).start()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as scratch:
        store = Path(scratch) / "portfolio.db"
        bpa(["standardize", "--db", str(store), "--fixtures", str(REPOSITORY / "fixtures")])
        with closing(open_query_log(store)) as log, closing(open_read_only(store)) as conn:

            def ask(question: str, steps: list[Any], after=None, **limits: Any):
                ScriptedApi.steps[:] = steps
                options = assistant.build_options(store, Path(scratch) / "session", **limits)
                options["env"] |= {
                    "ANTHROPIC_API_KEY": "not-a-key",
                    "ANTHROPIC_BASE_URL": f"http://127.0.0.1:{api.server_port}",
                }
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
            logged = list_queries(log)
            after = [tuple(row) for row in conn.execute(studies)]

    offered = {tool["name"] for tool in ScriptedApi.requests[0]["tools"]}
    by_tool = {call.tool: call.status for call in first.tool_calls}
    checks = {
        "the session had exactly the eight tools": first.ok
        and offered >= {OURS + name for name in QUERIES},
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
        "every question is in the log": [entry.ended for entry in logged]
        == [first.ended, follow_up.ended, turns.ended, cost.ended],
        "no study changed": before == after,
    }
    print(f"\nclaude-agent-sdk {sdk.__version__}, one request without results: {len(sent)} bytes")
    for name, passed in checks.items():
        print(f"  {'ok  ' if passed else 'FAIL'} {name}")
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
