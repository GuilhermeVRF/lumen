from collections.abc import Awaitable, Callable

from fastapi import Request, Response, status
from fastapi.responses import JSONResponse

CSRF_HEADER = "X-Requested-With"
CSRF_HEADER_VALUE = "lumen"

_UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
# Webhooks are called server-to-server and authenticate with their own secret.
_EXEMPT_PREFIXES = ("/api/webhooks/",)


async def csrf_middleware(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    """Reject state-changing requests that lack the app's custom header.

    Browsers only send custom headers cross-origin after a CORS preflight, which this
    API never grants, so the header proves the request came from the Lumen front end.
    It complements the SameSite=Strict session cookie.
    """
    path = request.url.path
    needs_check = (
        request.method in _UNSAFE_METHODS
        and path.startswith("/api/")
        and not path.startswith(_EXEMPT_PREFIXES)
    )
    if needs_check and request.headers.get(CSRF_HEADER) != CSRF_HEADER_VALUE:
        return JSONResponse(
            {"detail": "Requisição recusada (CSRF)."},
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return await call_next(request)
