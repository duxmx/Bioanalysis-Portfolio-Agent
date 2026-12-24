"""The pages as a local server (M8, ADR-0012, ADR-0013).

Every page is a plain GET and the only forms ask a question or start a new conversation.
The assistant is one page, which ``static/app.js`` shows as a panel over the others. Each request opens its own read-only connection on a worker
thread, because a SQLite connection belongs to the thread that opened it.

Adapted from Countersign's ``src/countersign/web/app.py``. Its sign-in, sessions, roles
and decision forms have no counterpart here: there is one user, on their own computer,
and nothing that can be changed.
"""

from __future__ import annotations

import logging
import secrets
import sqlite3
from collections.abc import Callable
from contextlib import asynccontextmanager, closing
from pathlib import Path
from typing import Any

from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import HTMLResponse, RedirectResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles
from starlette.types import ASGIApp

from portfolio_agent.db.query_log import list_queries
from portfolio_agent.query import (
    QueryError,
    StoreNotReadyError,
    UnknownValueError,
    open_read_only,
)
from portfolio_agent.query.queries import data_date
from portfolio_agent.web import pages
from portfolio_agent.web.chat import Chat, NotAskedError
from portfolio_agent.web.security import RequestGuard, SecurityHeaders, is_our_form

logger = logging.getLogger(__name__)

HOST = "127.0.0.1"
DEFAULT_PORT = 8000
NAV = (
    ("overview", "Overview"),
    ("studies", "Studies"),
    ("problems", "Data quality"),
    ("log", "Question history"),
)
ADDRESSES = {
    "overview": "/",
    "studies": "/studies",
    "problems": "/data-problems",
    "ask": "/ask",
    "log": "/log",
    "cro": "/cro/",
    "study": "/study/",
    "entry": "/log/",
    "static": "/static/",
}
ERRORS = {
    400: "That address was not understood.",
    403: "This page was out of date, so your question was not sent. Go back, reload the"
    " page and try again.",
    404: "There is no page at this address.",
    405: "This address does not accept that kind of request.",
    413: "That question is too long. Please shorten it and try again.",
    503: "The portfolio data is not ready yet. Please try again later.",
}


def link(page: str, name: object = "") -> str:
    return f"{ADDRESSES[page]}{name}"


def create_app(db_path: Path, chat: Chat, *, port: int = DEFAULT_PORT) -> ASGIApp:
    """The pages over the store at ``db_path``. Raises QueryError if it is not ready."""
    with closing(open_read_only(db_path)) as conn:
        data_date(conn)
    env = pages.environment()
    token = secrets.token_urlsafe(32)

    def render(
        name: str, context: dict[str, Any], *, active: str = "", code: int = 200
    ) -> Response:
        shared = {"link": link, "nav": NAV, "active": active, "demo": False}
        return HTMLResponse(env.get_template(name).render(**shared, **context), code)

    def error(code: int, message: str | None = None) -> Response:
        text = message or ERRORS.get(code, "Something went wrong. Please try again.")
        return render("error.html", {"code": code, "message": text}, code=code)

    def reads(work: Callable[[sqlite3.Connection, Request], pages.Page], active: str) -> Any:
        """A page that asks the store."""

        def answer(request: Request) -> Response:
            try:
                with closing(open_read_only(db_path)) as conn:
                    name, context = work(conn, request)
            except UnknownValueError:
                return error(404)
            except StoreNotReadyError as exc:
                logger.warning("The store is not ready: %s", exc)
                return error(503)
            except QueryError as exc:
                return error(400, str(exc))
            return render(name, context, active=active)

        return answer

    def ask_page(problem: str | None = None, draft: str = "", code: int = 200) -> Response:
        # Read before the log: a question answered in between is then shown, not lost.
        pending = chat.pending
        with closing(open_read_only(db_path)) as conn:
            said = [e for e in list_queries(conn) if e.id in set(chat.entries)]
        context = {
            "pending": pending,
            "missing": chat.missing(),
            "said": said,
            "token": token,
            "problem": problem,
            "draft": draft,
        }
        return render("ask.html", context, active="ask", code=code)

    def log_page(conn: sqlite3.Connection, _: Request) -> pages.Page:
        return "log.html", {"entries": list_queries(conn)[::-1]}

    def entry_page(conn: sqlite3.Connection, request: Request) -> pages.Page:
        number = request.path_params["id"]
        found = [e for e in list_queries(conn) if e.id == number]
        if not found:
            raise UnknownValueError("question", str(number), [])
        return "entry.html", {"entry": found[0]}

    async def ask(request: Request) -> Response:
        if request.method != "POST":
            return await run_in_threadpool(ask_page)
        form = await request.form()
        if not is_our_form(request, token, form.get("token")):
            return error(403)
        question = str(form.get("question") or "")
        try:
            if form.get("new"):
                chat.start_over()
                return RedirectResponse(link("ask"), 303)
            entry = await run_in_threadpool(chat.ask, question)
        except NotAskedError as exc:
            return await run_in_threadpool(ask_page, str(exc), question, 409)
        return RedirectResponse(f"{link('ask')}#q{entry}", 303)

    async def refused(_: Request, exc: Exception) -> Response:
        return error(exc.status_code if isinstance(exc, HTTPException) else 500)

    @asynccontextmanager
    async def lifespan(_: Starlette) -> Any:
        yield
        chat.close()

    app = Starlette(
        routes=[
            Route("/", reads(lambda c, _: pages.overview(c), "overview")),
            Route("/studies", reads(lambda c, _: pages.studies(c), "studies")),
            Route("/data-problems", reads(lambda c, _: pages.problems(c), "problems")),
            Route("/cro/{id}", reads(lambda c, r: pages.cro(c, r.path_params["id"]), "")),
            Route(
                "/study/{id}", reads(lambda c, r: pages.study(c, r.path_params["id"]), "studies")
            ),
            Route("/ask", ask, methods=["GET", "POST"]),
            Route("/log", reads(log_page, "log")),
            Route("/log/{id:int}", reads(entry_page, "log")),
            Mount("/static", StaticFiles(directory=pages.STATIC)),
        ],
        exception_handlers={HTTPException: refused, 500: refused},
        lifespan=lifespan,
    )
    hosts = {f"{name}:{port}" for name in (HOST, "localhost")}
    return SecurityHeaders(RequestGuard(app, allowed_hosts=hosts))
