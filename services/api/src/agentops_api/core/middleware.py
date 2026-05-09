from collections.abc import Awaitable, Callable

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from agentops_api.core.config import get_settings


class RequestBodyTooLargeError(Exception):
    pass


class RequestBodySizeLimitMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        max_bytes = get_settings().max_request_body_bytes
        content_length = _content_length(scope)
        if content_length is not None and content_length > max_bytes:
            await _payload_too_large_response(max_bytes)(scope, receive, send)
            return

        consumed = 0
        response_started = False

        async def limited_receive() -> Message:
            nonlocal consumed
            message = await receive()
            if message["type"] == "http.request":
                consumed += len(message.get("body", b""))
                if consumed > max_bytes:
                    raise RequestBodyTooLargeError
            return message

        async def tracking_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracking_send)
        except RequestBodyTooLargeError:
            if response_started:
                raise
            await _payload_too_large_response(max_bytes)(scope, receive, send)


def _content_length(scope: Scope) -> int | None:
    headers = dict(scope.get("headers") or [])
    raw_value = headers.get(b"content-length")
    if raw_value is None:
        return None
    try:
        return int(raw_value)
    except ValueError:
        return None


def _payload_too_large_response(
    max_bytes: int,
) -> Callable[[Scope, Receive, Send], Awaitable[None]]:
    return JSONResponse(
        status_code=413,
        content={
            "detail": "Request body too large",
            "max_request_body_bytes": max_bytes,
        },
    )
