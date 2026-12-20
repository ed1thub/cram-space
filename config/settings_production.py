"""Settings for a verified HTTPS deployment of Cram Space."""

from os import environ

from django.core.exceptions import ImproperlyConfigured

from .settings import *


SECRET_KEY = environ.get("CRAM_SPACE_SECRET_KEY", "")
if len(SECRET_KEY) < 50 or len(set(SECRET_KEY)) < 5 or SECRET_KEY.startswith("django-insecure-"):
    raise ImproperlyConfigured("Set CRAM_SPACE_SECRET_KEY to a strong, unique production secret.")

DEBUG = False
ALLOWED_HOSTS = [
    host.strip() for host in environ.get("CRAM_SPACE_ALLOWED_HOSTS", "").split(",") if host.strip()
]
if not ALLOWED_HOSTS or any(
    "*" in host or host.startswith(".") or "/" in host or any(char.isspace() for char in host)
    for host in ALLOWED_HOSTS
):
    raise ImproperlyConfigured("Set CRAM_SPACE_ALLOWED_HOSTS to explicit deployment hostnames.")

SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

# Start with a short HSTS policy and extend it once HTTPS has been verified.
try:
    SECURE_HSTS_SECONDS = int(environ.get("CRAM_SPACE_HSTS_SECONDS", "3600"))
except ValueError as error:
    raise ImproperlyConfigured("CRAM_SPACE_HSTS_SECONDS must be a positive integer.") from error
if SECURE_HSTS_SECONDS <= 0:
    raise ImproperlyConfigured("CRAM_SPACE_HSTS_SECONDS must be a positive integer.")

SECURE_HSTS_INCLUDE_SUBDOMAINS = environ.get("CRAM_SPACE_HSTS_INCLUDE_SUBDOMAINS") == "1"
SECURE_HSTS_PRELOAD = environ.get("CRAM_SPACE_HSTS_PRELOAD") == "1"
if SECURE_HSTS_PRELOAD and (
    not SECURE_HSTS_INCLUDE_SUBDOMAINS or SECURE_HSTS_SECONDS < 31536000
):
    raise ImproperlyConfigured("HSTS preload requires at least one year and HTTPS for all subdomains.")

# Enable only behind a trusted proxy that strips and sets X-Forwarded-Proto.
if environ.get("CRAM_SPACE_TRUST_PROXY_SSL_HEADER") == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

STATIC_ROOT = BASE_DIR / "staticfiles"
