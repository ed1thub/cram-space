from django.http import Http404
from django.shortcuts import render
from django.utils.cache import add_never_cache_headers
from django.utils.deprecation import MiddlewareMixin


class ApplicationNotFoundMiddleware(MiddlewareMixin):
    def process_exception(self, request, exception):
        if isinstance(exception, Http404) and request.resolver_match.namespace in (
            "rooms", "bookings", "circulation",
        ):
            response = render(request, "404.html", status=404)
            add_never_cache_headers(response)
            return response
        return None
