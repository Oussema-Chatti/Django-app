"""Login rate limiting shared by the API, the website, and the admin."""

import math
from functools import wraps

from django.shortcuts import render
from rest_framework.throttling import SimpleRateThrottle


class LoginRateThrottle(SimpleRateThrottle):
    """Count login attempts per client address, whichever login page is used."""

    scope = "login"

    def get_cache_key(self, request, view):
        return self.cache_format % {
            "scope": self.scope,
            "ident": self.get_ident(request),
        }


def rate_limited_login(view):
    """Apply the API's login limit to a regular Django login view."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if request.method == "POST":
            throttle = LoginRateThrottle()
            if not throttle.allow_request(request, view):
                response = render(request, "core/too_many_attempts.html", status=429)
                wait = throttle.wait()
                if wait is not None:
                    response["Retry-After"] = math.ceil(wait)
                return response
        return view(request, *args, **kwargs)

    return wrapper
