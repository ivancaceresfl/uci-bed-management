from urllib.parse import urlsplit


def _is_exact_http_origin(value):
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError:
        return False
    return bool(
        parsed.scheme in ("http", "https")
        and parsed.hostname
        and parsed.netloc
        and parsed.path == ""
        and parsed.query == ""
        and parsed.fragment == ""
        and parsed.username is None
        and parsed.password is None
        and (port is None or 1 <= port <= 65535)
    )


class ExactOriginValidator:
    def __init__(self, application, allowed_origins):
        self.application = application
        self.allowed_origins = frozenset(
            origin for origin in allowed_origins if _is_exact_http_origin(origin)
        )

    async def __call__(self, scope, receive, send):
        origins = [
            value
            for name, value in scope.get("headers", ())
            if name.lower() == b"origin"
        ]
        if len(origins) != 1:
            await send({"type": "websocket.close", "code": 4403})
            return
        try:
            origin = origins[0].decode("ascii")
        except UnicodeDecodeError:
            await send({"type": "websocket.close", "code": 4403})
            return
        if origin not in self.allowed_origins:
            await send({"type": "websocket.close", "code": 4403})
            return
        await self.application(scope, receive, send)
