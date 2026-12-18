import os
from unittest.mock import patch

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, override_settings

from config.settings import build_https_settings, parse_int_env


class HttpsSettingsTests(SimpleTestCase):
    def test_defaults_are_secure_cookies_without_redirect_or_hsts(self):
        with patch.dict(os.environ, {}, clear=True):
            cfg = build_https_settings(debug=False)
        self.assertIsNone(cfg["SECURE_PROXY_SSL_HEADER"])
        self.assertFalse(cfg["SECURE_SSL_REDIRECT"])
        self.assertTrue(cfg["SESSION_COOKIE_SECURE"])
        self.assertTrue(cfg["CSRF_COOKIE_SECURE"])
        self.assertEqual(cfg["SECURE_HSTS_SECONDS"], 0)
        self.assertFalse(cfg["SECURE_HSTS_INCLUDE_SUBDOMAINS"])
        self.assertFalse(cfg["SECURE_HSTS_PRELOAD"])

    def test_debug_disables_secure_cookies_by_default(self):
        with patch.dict(os.environ, {}, clear=True):
            cfg = build_https_settings(debug=True)
        self.assertFalse(cfg["SESSION_COOKIE_SECURE"])
        self.assertFalse(cfg["CSRF_COOKIE_SECURE"])

    def test_production_profile_behind_tls_proxy(self):
        env = {
            "USE_X_FORWARDED_PROTO": "True",
            "SECURE_SSL_REDIRECT": "True",
            "SECURE_HSTS_SECONDS": "31536000",
        }
        with patch.dict(os.environ, env, clear=True):
            cfg = build_https_settings(debug=False)
        self.assertEqual(cfg["SECURE_PROXY_SSL_HEADER"], ("HTTP_X_FORWARDED_PROTO", "https"))
        self.assertTrue(cfg["SECURE_SSL_REDIRECT"])
        self.assertEqual(cfg["SECURE_HSTS_SECONDS"], 31536000)
        self.assertTrue(cfg["SECURE_HSTS_INCLUDE_SUBDOMAINS"])
        self.assertFalse(cfg["SECURE_HSTS_PRELOAD"])

    def test_parse_int_env_rejects_invalid_values(self):
        with patch.dict(os.environ, {"SECURE_HSTS_SECONDS": "um-ano"}, clear=True):
            with self.assertRaises(ImproperlyConfigured):
                parse_int_env("SECURE_HSTS_SECONDS")


@override_settings(
    SECURE_SSL_REDIRECT=True,
    SECURE_REDIRECT_EXEMPT=[r"^health$"],
    ALLOWED_HOSTS=["testserver"],
)
class HttpsRedirectTests(SimpleTestCase):
    def test_http_requests_are_redirected_to_https(self):
        response = self.client.get("/api/punch-clock/history")
        self.assertEqual(response.status_code, 301)
        self.assertTrue(response["Location"].startswith("https://"))

    def test_health_is_exempt_from_redirect_for_internal_probes(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})
