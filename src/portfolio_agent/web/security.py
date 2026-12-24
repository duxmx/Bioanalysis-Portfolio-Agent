"""What makes a page safe to open (M8-REQ-03, ADR-0012, ADR-0013).

* **Headers on every response.** The policy allows scripts from our own files
  only, so markup that slipped past escaping still could not run (ADR-0013).
* **A known host.** A page on another site can point its own name at 127.0.0.1 and so
  reach a server that only listens locally. It cannot make the browser send our name.
* **A same-origin check and a token** on every form. A question is billed, so one from
  another site's page must not be asked.
* **A small form.** A question is a few sentences.

Adapted from Countersign's ``src/countersign/web/security.py``. Its token belongs to a
signed-in session. There is no sign-in here, so one token lasts as long as the server.
"""

from __future__ import annotations

import hmac
from collections.abc import Collection

from starlette.datastructures import Headers, MutableHeaders
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import PlainTextResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

# What a page can carry in itself as well, for a host that sets its own headers.
PAGE_POLICY = "; ".join(
    (
        "default-src 'none'",
        "script-src 'self'",
        "connect-src 'self'",
        "style-src 'self'",
        "img-src 'self'",
        "form-action 'self'",
        "base-uri 'none'",
    )
)
SECURITY_HEADERS: dict[str, str] = {
    "Content-Security-Policy": f"{PAGE_POLICY}; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    # Not no-referrer: a browser then sends "Origin: null" with our own form.
    "Referrer-Policy": "same-origin",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
}
MAX_FORM_BYTES = 64 * 1024


class SecurityHeaders:
    """ASGI middleware that adds ``SECURITY_HEADERS`` to every response, errors included."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for name, value in SECURITY_HEADERS.items():
                    headers[name] = value
                headers["Cache-Control"] = "no-store"
            await send(message)

        await self.app(scope, receive, send_with_headers)


class RequestGuard:
    """ASGI middleware that refuses an unknown host, or a body too large to be our form."""

    def __init__(self, app: ASGIApp, *, allowed_hosts: Collection[str]) -> None:
        self.app = app
        self.allowed_hosts = frozenset(host.lower() for host in allowed_hosts)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        if Headers(scope=scope).get("host", "").lower() not in self.allowed_hosts:
            refusal = PlainTextResponse("This is not the address of these pages.", 400)
            await refusal(scope, receive, send)
            return
        received = 0

        async def counted() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > MAX_FORM_BYTES:
                    raise HTTPException(413)
            return message

        await self.app(scope, counted, send)


def is_our_form(request: Request, token: str, submitted: object) -> bool:
    """Whether a form was sent from one of our own pages."""
    own = f"{request.url.scheme}://{request.url.netloc}"
    origin = request.headers.get("origin", own)
    return (
        hmac.compare_digest(origin.encode(), own.encode())
        and isinstance(submitted, str)
        and hmac.compare_digest(submitted.encode(), token.encode())
    )
