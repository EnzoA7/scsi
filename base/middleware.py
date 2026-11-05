"""Attach the authenticated user's brokerage to each incoming request."""


class TenantMiddleware:
    """Attach the authenticated user's brokerage to each request."""

    def __init__(self, get_response):
        """Store the next middleware or view in the request chain."""
        self.get_response = get_response

    def __call__(self, request):
        """Expose the request user's brokerage as the request tenant."""
        user = getattr(request, 'user', None)
        if user is not None and user.is_authenticated:
            request.tenant = getattr(user, 'brokerage', None)
        else:
            request.tenant = None
        return self.get_response(request)
