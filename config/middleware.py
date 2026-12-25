from django.core.exceptions import PermissionDenied
from django.db import OperationalError
from django.http import Http404, HttpResponseNotAllowed
from django.shortcuts import render
from django.utils.cache import add_never_cache_headers
from django.utils.deprecation import MiddlewareMixin


class ApplicationErrorMiddleware(MiddlewareMixin):
    def process_response(self, request, response):
        # Logging in after a session ends returns to the button's own address, which only accepts a POST.
        if not isinstance(response, HttpResponseNotAllowed):
            return response
        page = render(request, "405.html", status=405)
        page["Allow"] = response["Allow"]
        add_never_cache_headers(page)
        return page

    def process_exception(self, request, exception):
        if isinstance(exception, Http404) and request.resolver_match.namespace in (
            "rooms", "bookings", "circulation", "shop",
        ):
            status = 404
        elif isinstance(exception, PermissionDenied):
            status = 403
        elif isinstance(exception, OperationalError) and "database is locked" in str(exception).lower():
            # Another writer outlasted SQLite's busy timeout; the transaction rolled back.
            status = 503
        else:
            return None
        response = render(request, f"{status}.html", status=status)
        add_never_cache_headers(response)
        return response
