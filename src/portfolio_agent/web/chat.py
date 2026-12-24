"""The one conversation this server holds, and what it may spend (M8-REQ-02).

There is one user, on their own computer, so there is one conversation. What was said is
kept in the query log and not here; this remembers only which entries belong to it.
"""

from __future__ import annotations

import importlib.util
import logging
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from typing import Any

from portfolio_agent import assistant
from portfolio_agent.db.query_log import open_query_log

DEFAULT_MAX_TOTAL_USD = 1.0
MAX_QUESTION = 2000

logger = logging.getLogger(__name__)


class NotAskedError(Exception):
    """The question was not put to the model, and nothing was billed.

    Says why to a visitor. What only the person running the server can act on is logged.
    """


class Chat:
    def __init__(
        self,
        db_path: Path,
        *,
        model: str = assistant.DEFAULT_MODEL,
        max_cost: float = assistant.DEFAULT_MAX_COST_USD,
        max_total: float = DEFAULT_MAX_TOTAL_USD,
        sdk: Any = None,
    ) -> None:
        self.db_path = db_path
        self.model = model
        self.max_cost = max_cost
        self.max_total = max_total
        self.spent = 0.0
        self.entries: list[int] = []
        self.pending: str | None = None
        self._sdk = sdk
        self._last: assistant.Outcome | None = None
        self._asking = Lock()
        # The SDK keeps a session here, and a follow-up has to find it again.
        self._workspace = TemporaryDirectory(prefix="session-", ignore_cleanup_errors=True)

    def close(self) -> None:
        self._workspace.cleanup()

    def missing(self) -> str | None:
        """What has to be set up before a question can be asked, if anything."""
        if not assistant.api_key_is_set():
            return "no_key"
        if self._sdk is None and importlib.util.find_spec("claude_agent_sdk") is None:
            return "no_sdk"
        return None

    def start_over(self) -> None:
        with self._turn():
            self.entries, self._last = [], None

    def ask(self, question: str) -> int:
        """Put a question to the model. Returns its entry in the query log.

        Raises NotAskedError, before anything is billed, if it cannot be asked.
        """
        question = question.strip()
        if not question:
            raise NotAskedError("Write a question first.")
        if len(question) > MAX_QUESTION:
            raise NotAskedError(f"A question can be at most {MAX_QUESTION} characters long.")
        if self.missing():
            raise NotAskedError("The assistant is not available right now.")
        with self._turn():
            if self.spent + self.max_cost > self.max_total:
                logger.warning(
                    "About %.2f of the %.2f USD allowed is spent, so no more is asked. Restart"
                    " the server to go on, or raise --max-total.",
                    self.spent,
                    self.max_total,
                )
                raise NotAskedError(
                    "The assistant has reached its limit for this session. Everything else on"
                    " this site still works."
                )
            try:
                log = open_query_log(self.db_path)
            except sqlite3.Error as exc:
                logger.warning("The question log cannot be written: %s", exc)
                raise NotAskedError("The assistant is not available right now.") from exc
            self.pending = question
            try:
                with closing(log):
                    return self._put(question, log)
            finally:
                self.pending = None

    def _put(self, question: str, log: sqlite3.Connection) -> int:
        options = assistant.build_options(
            self.db_path, Path(self._workspace.name), model=self.model, max_cost=self.max_cost
        )
        outcome = None
        try:
            outcome = assistant.ask(
                question, options, sdk=self._sdk or assistant.load_sdk(), log=log, after=self._last
            )
        finally:
            # A cost that is not known is taken to be the most it could be.
            known = outcome is not None and outcome.cost_usd is not None
            if outcome is None or outcome.ended != "wrong_tools":
                self.spent += outcome.cost_usd if known else self.max_cost
        self._last = outcome
        entry = log.execute("SELECT last_insert_rowid()").fetchone()[0]
        self.entries.append(entry)
        return entry

    def _turn(self) -> _Turn:
        return _Turn(self._asking)


class _Turn:
    """Holds the lock, or says at once that another question is being answered."""

    def __init__(self, lock: Lock) -> None:
        self._lock = lock

    def __enter__(self) -> None:
        if not self._lock.acquire(blocking=False):
            raise NotAskedError(
                "Another question is being answered. Please wait for it, then try again."
            )

    def __exit__(self, *_: object) -> None:
        self._lock.release()
