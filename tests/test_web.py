"""The web pages and the chat (M8, ADR-0012). No model and no network.

Adapted from the idea of Countersign's ``tests/test_web_security.py``: plant what a
hostile record or answer could hold, and read what the page makes of it.
"""

from __future__ import annotations

import re
from html.parser import HTMLParser

import pytest
from starlette.testclient import TestClient
from test_assistant import init, result, returned, said, scripted, use

from portfolio_agent import query as q
from portfolio_agent.cli import main
from portfolio_agent.db import connect
from portfolio_agent.db.query_log import list_queries
from portfolio_agent.web import views
from portfolio_agent.web.app import create_app
from portfolio_agent.web.chat import Chat
from portfolio_agent.web.security import SECURITY_HEADERS

HERE = "http://127.0.0.1:8000"
HOSTILE = '<script>alert(1)</script><img src=x onerror="alert(1)">'


class Tags(HTMLParser):
    """Every tag of a page, with its attributes."""

    def __init__(self, html: str) -> None:
        super().__init__()
        self.found: list[tuple[str, dict[str, str | None]]] = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.found.append((tag, dict(attrs)))

    def named(self, name):
        return [attrs for tag, attrs in self.found if tag == name]


def assert_harmless(html: str) -> None:
    """No script, no picture, no inline style or handler, and no link off the page."""
    for tag, attrs in Tags(html).found:
        assert tag not in ("script", "img", "iframe", "object", "style"), tag
        assert not [a for a in attrs if a.startswith("on") or a == "style"], attrs
        assert "javascript:" not in (attrs.get("href") or "")


@pytest.fixture
def path(loaded, tmp_path):
    return tmp_path / "portfolio.db"


@pytest.fixture
def key(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-key")


ANSWER = (init(), use(1, study_id="ST-001"), returned(1, '{"a":1}'), said("x"), result())


@pytest.fixture
def server(path):
    """Builds a client over a scripted model. ``seen`` is what the model was asked."""
    chats = []

    def build(*messages, **limits):
        sdk, seen = scripted(*(messages or ANSWER))
        chat = Chat(path, sdk=sdk, **limits)
        chats.append(chat)
        client = TestClient(create_app(path, chat), base_url=HERE, follow_redirects=False)
        client.seen, client.chat = seen, chat
        return client

    yield build
    for chat in chats:
        chat.close()


def token(client) -> str:
    return re.search(r'name="token" value="([^"]+)"', client.get("/ask").text)[1]


def ask(client, question="How is ST-001?", **more):
    return client.post("/ask", data={"token": token(client), "question": question, **more})


# The portfolio pages


def test_every_page_opens_without_a_key(server, store, monkeypatch):
    """Covers: M8-REQ-01a, M8-REQ-01b, M8-REQ-01e"""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    client = server()
    studies = [f"/study/{s.study_id}" for s in q.list_studies(store).studies]
    cros = [f"/cro/{r.group}" for r in q.portfolio_summary(store, "cro").rows if r.group]
    assert (len(studies), len(cros)) == (40, 8)
    for page in ["/", "/studies", "/data-problems", "/ask", "/log", *studies, *cros]:
        reply = client.get(page)
        assert reply.status_code == 200, page
        assert_harmless(reply.text)


def test_the_overview_shows_what_the_query_layer_returns(server, store):
    """Covers: M8-REQ-01a, M8-REQ-01c"""
    html = server().get("/").text
    for milestone in q.overdue_milestones(store).milestones:
        assert milestone.milestone_id in html
    for row in q.portfolio_summary(store, "cro").rows:
        assert f"{row.on_time} of {row.due}</span>" in html
    assert html.count(">Stalled</span>") == q.forecast_slip(store).stalled_count == 8


def test_what_is_likely_to_be_late_is_open_soon_and_likely(server, store):
    """Covers: M8-REQ-01a"""
    html = server().get("/").text
    section = html.split("Likely to be late soon")[1].split('id="overdue"')[0]
    shown = re.findall(r"TASK-\d+", section)
    assert "TASK-00077" in shown  # due in four days, 99 per cent
    assert "TASK-00036" not in shown  # as likely, but due in June
    assert "TASK-00023" not in shown  # overdue already, and listed as that


def test_what_is_not_known_is_said_to_be_unknown(server):
    """Covers: M8-REQ-01d"""
    client = server()
    assert "to unknown</dd>" in client.get("/study/ST-016").text  # no planned end
    assert "no record in the sample tracker" in client.get("/study/ST-005").text
    assert "CRO not known" in client.get("/study/ST-022").text
    assert views.days(None) == views.percent(None) == views.day(None) == "unknown"
    assert (views.days(0), views.percent(0)) == ("0 days", "0%")


def test_a_forecast_is_never_called_certain():
    """Covers: M8-REQ-01d"""
    assert views.chance(1.0) == "over 99%"
    assert views.chance(0.0) == "under 1%"
    assert views.percent(1.0) == "100%"


@pytest.mark.parametrize("page", ["/study/ST-999", "/cro/CRO-99", "/log/7", "/nothing"])
def test_an_address_with_nothing_there_says_so(server, page):
    """Covers: M8-REQ-01b"""
    reply = server().get(page)
    assert reply.status_code == 404
    assert "Not found" in reply.text


# Safety


def test_markup_in_the_data_stays_text(path, server):
    """Covers: M8-REQ-03b"""
    # The tables refuse a change on purpose, so a hostile record is loaded, not edited.
    conn = connect(path)
    for (name,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'trigger'").fetchall():
        conn.execute(f"DROP TRIGGER {name}")
    conn.execute("UPDATE milestones SET untrusted_note = ?", (HOSTILE,))
    conn.execute("UPDATE studies SET untrusted_name = ?", (HOSTILE,))
    conn.execute("UPDATE quality_issues SET raw_value = ?, detail = ?", (HOSTILE, HOSTILE))
    conn.commit()
    conn.close()
    client = server()
    for page in ("/", "/study/ST-022", "/data-problems", "/cro/CRO-01"):
        assert_harmless(client.get(page).text)
    assert "&lt;script&gt;" in client.get("/study/ST-022").text


@pytest.mark.parametrize(
    "text",
    [
        HOSTILE,
        "[click](javascript:alert(1))",
        "[click](https://evil.example)",
        "![x](https://evil.example/?q=secret)",
        "<https://evil.example>",
        "[a]\n\n[a]: https://evil.example",
        "| a |\n|:-:|\n| <b onclick=x>b</b> |",
    ],
)
def test_an_answer_cannot_become_a_link_a_picture_or_a_script(text):
    """Covers: M8-REQ-03b"""
    html = str(views.answer(text))
    assert_harmless(html)
    assert not Tags(html).named("a")


def test_an_answer_keeps_its_tables_and_emphasis():
    """Covers: M8-REQ-02b"""
    html = str(views.answer("# Top\n\n**19** overdue\n\n| a |\n|--:|\n| 1 |"))
    assert "<h4>Top</h4>" in html
    assert "<strong>19</strong>" in html
    assert "<td>1</td>" in html


def test_every_response_refuses_scripts(server):
    """Covers: M8-REQ-03b"""
    client = server()
    replies = [client.get(p) for p in ("/", "/nothing", "/static/pages.css")]
    replies.append(client.get("/", headers={"host": "evil.example"}))
    for reply in replies:
        for name, value in SECURITY_HEADERS.items():
            assert reply.headers[name] == value
    assert "script-src" not in SECURITY_HEADERS["Content-Security-Policy"]
    assert SECURITY_HEADERS["Content-Security-Policy"].startswith("default-src 'none'")


def test_another_host_name_is_refused(server):
    """Covers: M8-REQ-03c"""
    client = server()
    assert client.get("/", headers={"host": "evil.example:8000"}).status_code == 400
    assert client.get("/", headers={"host": "localhost:8000"}).status_code == 200


def test_a_question_from_another_page_is_not_asked(server, key):
    """Covers: M8-REQ-03d"""
    client = server()
    form = {"token": token(client), "question": "How is ST-001?"}
    replies = [
        client.post("/ask", data={**form, "token": "guess"}),
        client.post("/ask", data={"question": "How is ST-001?"}),
        client.post("/ask", data=form, headers={"origin": "https://evil.example"}),
        client.post("/ask", data=form, headers={"origin": "null"}),
    ]
    assert [r.status_code for r in replies] == [403] * 4
    assert client.post("/ask", data={**form, "question": "x" * 70_000}).status_code == 413
    assert client.seen == []


def test_the_pages_write_nothing_but_the_log(server, key, path):
    """Covers: M8-REQ-03a"""

    def dump():
        conn = connect(path)
        lines = [x for x in conn.iterdump() if '"query_log"' not in x and "sqlite_seq" not in x]
        conn.close()
        return lines

    before = dump()
    client = server()
    for page in ("/", "/studies", "/study/ST-001", "/cro/CRO-01", "/log"):
        client.get(page)
    ask(client)
    assert dump() == before


# The chat


def test_an_answer_is_shown_with_what_it_rests_on(server, key, store):
    """Covers: M8-REQ-02a, M8-REQ-02b"""
    client = server()
    reply = ask(client)
    assert (reply.status_code, reply.headers["location"]) == (303, "/ask#q1")
    for page in ("/ask", "/log/1"):
        html = client.get(page).text
        assert "ST-001 is a PK study." in html
        assert "study_id=ST-001" in html
        assert "0.0020 USD" in html
    assert "How is ST-001?" in client.get("/log").text
    assert [e.question for e in list_queries(store)] == ["How is ST-001?"]


def test_reloading_does_not_ask_again(server, key):
    """Covers: M8-REQ-02a"""
    client = server()
    ask(client)
    client.get("/ask")
    client.get("/ask")
    assert len(client.seen) == 1


def test_a_follow_up_continues_until_a_new_conversation(server, key):
    """Covers: M8-REQ-02a"""
    client = server()
    ask(client)
    ask(client, "And ST-002?")
    ask(client, new="1")
    assert "And ST-002?" not in client.get("/ask").text
    ask(client, "And ST-003?")
    assert [options.resume for _, options in client.seen] == [None, "s", None]


def test_an_incomplete_answer_is_said_to_be_one(server, key):
    """Covers: M8-REQ-02b"""
    client = server(init(), result("error_max_turns", text="Half of"))
    ask(client)
    assert "This is not a complete answer" in client.get("/ask").text


def test_without_a_key_there_is_no_form(server, monkeypatch):
    """Covers: M8-REQ-02c"""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    client = server()
    html = client.get("/ask").text
    assert "ANTHROPIC_API_KEY" in html
    assert not Tags(html).named("form")


def test_without_the_sdk_the_page_says_how_to_get_it(server, key, monkeypatch):
    """Covers: M8-REQ-02c"""
    client = server()
    client.chat._sdk = None
    monkeypatch.setattr("importlib.util.find_spec", lambda _: None)
    html = client.get("/ask").text
    assert "requirements-assistant.txt" in html
    assert not Tags(html).named("form")


def test_the_server_stops_asking_at_its_total(server, key):
    """Covers: M8-REQ-02d"""
    client = server(init(), said("x"), result(cost=0.06), max_cost=0.05, max_total=0.10)
    assert ask(client).status_code == 303
    reply = ask(client, "And then?")
    assert reply.status_code == 409
    assert "And then?</textarea>" in reply.text  # what was typed is not lost
    assert len(client.seen) == 1


def test_a_question_that_breaks_counts_as_the_most_it_could_cost(path, key):
    """Covers: M8-REQ-02d"""
    sdk, _ = scripted(init(), raises=RuntimeError("broken"))
    chat = Chat(path, sdk=sdk, max_cost=0.05)
    with pytest.raises(RuntimeError):
        chat.ask("How is ST-001?")
    chat.close()
    assert chat.spent == 0.05


def test_one_question_at_a_time(server, key):
    """Covers: M8-REQ-02d"""
    client = server()
    with client.chat._turn():
        reply = ask(client)
    assert reply.status_code == 409
    assert "Another question is being answered" in reply.text
    assert client.seen == []


@pytest.mark.parametrize("question", ["   ", "x" * 2001])
def test_a_question_that_makes_no_sense_is_not_asked(server, key, question):
    """Covers: M8-REQ-02d"""
    client = server()
    assert ask(client, question).status_code == 409
    assert client.seen == []


# The command


def test_the_server_listens_on_this_computer_only(path, monkeypatch, capsys):
    """Covers: M8-REQ-03c"""
    started = []
    monkeypatch.setattr("uvicorn.run", lambda _, **options: started.append(options))
    assert main(["web", "--db", str(path), "--port", "8123"]) == 0
    assert (started[0]["host"], started[0]["port"]) == ("127.0.0.1", 8123)
    assert "http://127.0.0.1:8123" in capsys.readouterr().out


def test_nothing_is_served_without_a_store_or_with_no_limit(path, tmp_path, monkeypatch, capsys):
    """Covers: M8-REQ-02d"""
    monkeypatch.setattr("uvicorn.run", lambda *_, **__: pytest.fail("served"))
    assert main(["web", "--db", str(tmp_path / "none.db")]) == 1
    assert main(["web", "--db", str(path), "--max-total", "nan"]) == 2
    assert capsys.readouterr().err
