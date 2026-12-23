"""``bpa mcp`` in a child process, spoken to over its real stdin and stdout by
the MCP SDK's client, as a host would launch it (M5). No model and no network.

Adapted from Countersign's ``tests/test_mcp_stdio.py``.
"""

from __future__ import annotations

import os
import sys

import anyio
import pytest
from mcp import Client, StdioServerParameters

from portfolio_agent.cli import main
from portfolio_agent.query import QUERIES


def test_the_server_speaks_mcp_over_stdio(loaded, tmp_path):
    """Covers: M5-REQ-05a, ADR-0007"""
    source = os.pathsep.join(p for p in sys.path if p.endswith("src"))
    params = StdioServerParameters(
        command=sys.executable,
        args=[
            "-c",
            "from portfolio_agent.cli import main; raise SystemExit(main())",
            "mcp",
            "--db",
            str(tmp_path / "portfolio.db"),
        ],
        env={**os.environ, "PYTHONPATH": source},
    )

    async def session():
        async with Client(params, read_timeout_seconds=60) as client:
            names = {t.name for t in (await client.list_tools()).tools}
            answer = await client.call_tool("get_study", {"study_id": "ST-001"})
            refused = await client.call_tool("list_studies", {"cro_name": "CRO-01"})
            return names, answer, refused, client.server_info

    names, answer, refused, info = anyio.run(session)
    assert names == set(QUERIES)
    assert answer.structured_content["study"]["study_id"] == "ST-001"
    assert refused.is_error
    assert info.name == "bioanalysis-portfolio"


@pytest.mark.parametrize("exists", [False, True])
def test_a_store_with_nothing_in_it_is_refused_at_the_start(db, tmp_path, capsys, exists):
    """Nothing is printed to stdout, which would be read as the protocol.

    Covers: M5-REQ-05b
    """
    path = tmp_path / ("portfolio.db" if exists else "missing.db")
    assert main(["mcp", "--db", str(path)]) == 1
    printed = capsys.readouterr()
    assert "run `bpa standardize` first" in printed.err
    assert printed.out == ""
    assert path.exists() is exists
