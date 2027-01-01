"""Tests for production settings, the shared cache, and Sentry privacy."""

import json
import os
import runpy
from pathlib import Path
from unittest import mock

import sentry_sdk
from django.core.exceptions import ImproperlyConfigured
from django.core.mail import send_mail
from django.test import Client, SimpleTestCase, override_settings
from django.urls import path
from sentry_sdk.transport import Transport

from core.cache import JSONSerializer
from finance_tracker.sentry import init_sentry

SETTINGS_FILE = Path(__file__).resolve().parents[2] / "finance_tracker/settings.py"


def load_settings(**env):
    """Evaluate the settings file as if only these variables were set."""
    with mock.patch.dict(os.environ, env, clear=True):
        return runpy.run_path(str(SETTINGS_FILE))


class ProductionSettingsTests(SimpleTestCase):
    def test_debug_is_off_and_a_secret_key_is_required_by_default(self):
        with self.assertRaises(ImproperlyConfigured):
            load_settings()
        self.assertFalse(load_settings(DJANGO_SECRET_KEY="x")["DEBUG"])

    def test_production_is_secure_by_default(self):
        settings = load_settings(DJANGO_SECRET_KEY="x")
        self.assertTrue(settings["SECURE_SSL_REDIRECT"])
        self.assertTrue(settings["SESSION_COOKIE_SECURE"])
        self.assertTrue(settings["CSRF_COOKIE_SECURE"])
        self.assertGreater(settings["SECURE_HSTS_SECONDS"], 0)
        self.assertEqual(settings["CORS_ALLOWED_ORIGIN_REGEXES"], [])

    def test_plain_http_still_works_locally(self):
        for env in (
            {"DJANGO_DEBUG": "true"},
            {"DJANGO_SECRET_KEY": "x", "DJANGO_HTTPS": "false"},
        ):
            with self.subTest(env=env):
                settings = load_settings(**env)
                self.assertFalse(settings["SECURE_SSL_REDIRECT"])
                self.assertFalse(settings["SESSION_COOKIE_SECURE"])
                self.assertEqual(settings["SECURE_HSTS_SECONDS"], 0)

    def test_forwarded_proto_is_trusted_only_behind_a_proxy(self):
        direct = load_settings(DJANGO_SECRET_KEY="x")
        proxied = load_settings(DJANGO_SECRET_KEY="x", DJANGO_NUM_PROXIES="1")
        self.assertIsNone(direct["SECURE_PROXY_SSL_HEADER"])
        self.assertEqual(
            proxied["SECURE_PROXY_SSL_HEADER"], ("HTTP_X_FORWARDED_PROTO", "https")
        )

    def test_requests_behind_a_tls_proxy(self):
        settings = load_settings(DJANGO_SECRET_KEY="x", DJANGO_NUM_PROXIES="1")
        names = [name for name in settings if name.startswith("SECURE_")]
        with override_settings(**{name: settings[name] for name in names}):
            client = Client()
            response = client.get("/accounts/login/")
            self.assertEqual(response.status_code, 301)
            self.assertTrue(response["Location"].startswith("https://"))
            # Kubernetes probes and Prometheus use plain HTTP inside the cluster.
            for url in ("/health/live/", "/metrics"):
                self.assertEqual(client.get(url).status_code, 200, url)
            response = client.get("/accounts/login/", HTTP_X_FORWARDED_PROTO="https")
            self.assertEqual(response.status_code, 200)
            self.assertIn("Strict-Transport-Security", response.headers)

    def test_prometheus_can_scrape_a_pod_by_its_ip(self):
        for pod_ip, host in (("10.1.2.3", "10.1.2.3"), ("fd00::3", "[fd00::3]")):
            with self.subTest(pod_ip=pod_ip):
                settings = load_settings(
                    DJANGO_SECRET_KEY="x",
                    DJANGO_ALLOWED_HOSTS="fintrack.example.com",
                    DJANGO_POD_IP=pod_ip,
                )
                with override_settings(
                    ALLOWED_HOSTS=settings["ALLOWED_HOSTS"],
                    SECURE_SSL_REDIRECT=settings["SECURE_SSL_REDIRECT"],
                    SECURE_REDIRECT_EXEMPT=settings["SECURE_REDIRECT_EXEMPT"],
                ):
                    response = Client().get("/metrics", HTTP_HOST=f"{host}:8000")
                    self.assertContains(response, "django_http_requests")
                    # Other addresses are still rejected.
                    response = Client().get("/metrics", HTTP_HOST="10.9.9.9:8000")
                    self.assertEqual(response.status_code, 400)

    def test_redis_is_used_when_configured(self):
        self.assertIn(
            "locmem", load_settings(DJANGO_DEBUG="true")["CACHES"]["default"]["BACKEND"]
        )
        cache = load_settings(DJANGO_DEBUG="true", REDIS_URL="redis://r:6379/0")[
            "CACHES"
        ]["default"]
        self.assertIn("RedisCache", cache["BACKEND"])
        self.assertEqual(cache["OPTIONS"]["serializer"], "core.cache.JSONSerializer")


class JSONSerializerTests(SimpleTestCase):
    def test_round_trip(self):
        serializer = JSONSerializer()
        history = [1766692800.25, 1766692700.5]
        self.assertEqual(serializer.loads(serializer.dumps(history)), history)


class RecordingTransport(Transport):
    def __init__(self):
        super().__init__()
        self.events = []

    def capture_envelope(self, envelope):
        self.events += [item.payload.json for item in envelope.items]


def crash(request):
    amount = "secret-local-variable"
    raise ValueError(f"secret-exception-message {amount}")


urlpatterns = [path("crash/", crash)]


@override_settings(ROOT_URLCONF=__name__)
class SentryPrivacyTests(SimpleTestCase):
    def setUp(self):
        self.transport = RecordingTransport()
        init_sentry("https://key@sentry.invalid/1", transport=self.transport)
        self.addCleanup(sentry_sdk.init)

    def test_errors_are_reported_without_private_data(self):
        response = Client(raise_request_exception=False).post(
            "/crash/?code=secret-query",
            {"amount": "secret-body"},
            HTTP_X_FORWARDED_FOR="203.0.113.9",
            HTTP_AUTHORIZATION="Bearer secret-token",
            HTTP_COOKIE="sessionid=secret-session",
        )
        self.assertEqual(response.status_code, 500)

        self.assertEqual(len(self.transport.events), 1)
        event = self.transport.events[0]
        error = event["exception"]["values"][-1]
        self.assertEqual(error["type"], "ValueError")
        self.assertEqual(error["stacktrace"]["frames"][-1]["function"], "crash")
        # Source lines are our own code, so ignore them when looking for leaks.
        for frame in error["stacktrace"]["frames"]:
            for key in ("pre_context", "context_line", "post_context"):
                frame.pop(key, None)
        sent = json.dumps(event)
        self.assertNotIn("secret-", sent)
        self.assertNotIn("203.0.113.9", sent)

    def test_logged_exceptions_are_reported(self):
        import logging

        with mock.patch(
            "django.core.mail.backends.locmem.EmailBackend.send_messages",
            side_effect=OSError("secret-recipient@example.com"),
        ):
            try:
                send_mail("s", "b", "from@example.com", ["to@example.com"])
            except OSError:
                logging.getLogger("core.views").exception("Could not email %s", "secret-x")
        self.assertEqual(len(self.transport.events), 1)
        self.assertEqual(
            self.transport.events[0]["exception"]["values"][-1]["type"], "OSError"
        )
