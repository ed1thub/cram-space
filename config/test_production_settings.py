import os
import runpy
import secrets
from unittest import skipUnless
from unittest.mock import patch

from django.apps import apps
from django.conf import settings
from django.contrib.auth.models import Group, User
from django.core.checks import run_checks
from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse


DOCKER_FILES = settings.BASE_DIR / ".dockerignore"


class DockerBuildTests(SimpleTestCase):
    @skipUnless(DOCKER_FILES.exists(), "The Docker image does not contain .dockerignore.")
    def test_every_project_app_is_copied_into_the_image(self):
        # .dockerignore leaves out everything it does not name, so a new app must be added there.
        copied = DOCKER_FILES.read_text(encoding="utf-8").splitlines()
        for app in apps.get_app_configs():
            if not app.name.startswith("django.") and (settings.BASE_DIR / app.name).is_dir():
                with self.subTest(app=app.name):
                    self.assertIn(f"!{app.name}/**", copied)


class ProductionSettingsTests(TestCase):
    host = "booking.example.test"

    def load_settings(self, **overrides):
        environment = {
            "CRAM_SPACE_SECRET_KEY": secrets.token_urlsafe(64),
            "CRAM_SPACE_ALLOWED_HOSTS": self.host,
            "CRAM_SPACE_HSTS_SECONDS": "31536000",
            "CRAM_SPACE_HSTS_INCLUDE_SUBDOMAINS": "1",
            "CRAM_SPACE_HSTS_PRELOAD": "1",
            "CRAM_SPACE_TRUST_PROXY_SSL_HEADER": "0",
            **overrides,
        }
        with patch.dict(os.environ, environment):
            return runpy.run_module("config.settings_production")

    def test_local_debug_can_be_turned_off(self):
        for value, expected in (("0", False), ("1", True), ("", True)):
            with self.subTest(value=value), patch.dict(os.environ, {"CRAM_SPACE_DEBUG": value}):
                self.assertIs(runpy.run_module("config.settings")["DEBUG"], expected)

    def production_overrides(self, **overrides):
        profile = self.load_settings(**overrides)
        keys = (
            "SECRET_KEY", "DEBUG", "ALLOWED_HOSTS", "SECURE_SSL_REDIRECT",
            "SESSION_COOKIE_SECURE", "CSRF_COOKIE_SECURE", "SECURE_HSTS_SECONDS",
            "SECURE_HSTS_INCLUDE_SUBDOMAINS", "SECURE_HSTS_PRELOAD", "STATIC_ROOT",
        )
        return {key: profile[key] for key in keys}

    def test_production_rejects_missing_or_insecure_configuration(self):
        for invalid in (
            {"CRAM_SPACE_SECRET_KEY": ""},
            {"CRAM_SPACE_SECRET_KEY": "django-insecure-" + "a" * 60},
            {"CRAM_SPACE_ALLOWED_HOSTS": ""},
            {"CRAM_SPACE_ALLOWED_HOSTS": "*"},
            {"CRAM_SPACE_HSTS_SECONDS": "0"},
            {"CRAM_SPACE_HSTS_SECONDS": "3600"},
            {"CRAM_SPACE_HSTS_INCLUDE_SUBDOMAINS": "0"},
        ):
            with self.subTest(invalid=list(invalid)), self.assertRaises(ImproperlyConfigured):
                self.load_settings(**invalid)

    def test_full_https_profile_passes_deployment_checks(self):
        with override_settings(**self.production_overrides()):
            self.assertEqual(run_checks(include_deployment_checks=True), [])

    def test_hsts_subdomains_preload_and_proxy_trust_are_explicit(self):
        profile = self.load_settings(
            CRAM_SPACE_HSTS_SECONDS="3600",
            CRAM_SPACE_HSTS_INCLUDE_SUBDOMAINS="0",
            CRAM_SPACE_HSTS_PRELOAD="0",
        )
        self.assertEqual(profile["SECURE_HSTS_SECONDS"], 3600)
        self.assertFalse(profile["SECURE_HSTS_INCLUDE_SUBDOMAINS"])
        self.assertFalse(profile["SECURE_HSTS_PRELOAD"])
        self.assertNotIn("SECURE_PROXY_SSL_HEADER", profile)
        self.assertEqual(
            self.load_settings(CRAM_SPACE_TRUST_PROXY_SSL_HEADER="1")["SECURE_PROXY_SSL_HEADER"],
            ("HTTP_X_FORWARDED_PROTO", "https"),
        )

    def test_secure_redirect_headers_and_authentication_cookies(self):
        password = secrets.token_urlsafe(24)
        user = User.objects.create_user(username="production_student", password=password)
        user.groups.add(Group.objects.create(name="Member"))
        login_url = reverse("login")
        with override_settings(**self.production_overrides()):
            redirect = self.client.get(login_url, HTTP_HOST=self.host)
            self.assertEqual(redirect.status_code, 301)
            self.assertEqual(redirect.url, f"https://{self.host}{login_url}")
            self.assertEqual(self.client.get(login_url, HTTP_HOST="wrong.example.test").status_code, 400)
            response = self.client.get(login_url, secure=True, HTTP_HOST=self.host)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response["Strict-Transport-Security"], "max-age=31536000; includeSubDomains; preload")
            self.assertTrue(response.cookies["csrftoken"]["secure"])
            response = self.client.post(
                login_url, {"username": user.username, "password": password},
                secure=True, HTTP_HOST=self.host,
            )
            self.assertEqual(response.status_code, 302)
            self.assertTrue(response.cookies["sessionid"]["secure"])
