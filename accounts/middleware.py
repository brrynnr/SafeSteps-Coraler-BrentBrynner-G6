import time

from django.contrib import messages
from django.contrib.auth import logout

MAX_SESSION_SECONDS = 12 * 60 * 60  # BR-04: 12 hours maximum


class AbsoluteSessionTimeoutMiddleware:
    """Ends a session 12 hours after it started, even if the user stays active."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            started = request.session.setdefault("session_started", int(time.time()))
            if time.time() - started > MAX_SESSION_SECONDS:
                logout(request)
                messages.error(request, "Your session has expired. Please log in again.")
        return self.get_response(request)