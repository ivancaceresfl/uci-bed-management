from rest_framework.throttling import SimpleRateThrottle


class WebSocketTicketThrottle(SimpleRateThrottle):
    scope = "websocket_ticket"
    rate = "10/min"

    def get_rate(self):
        return self.rate

    def get_cache_key(self, request, view):
        if not request.user.is_authenticated:
            return None
        return self.cache_format % {
            "scope": self.scope,
            "ident": request.user.pk,
        }
