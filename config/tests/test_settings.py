import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.conf import settings as django_settings
from django.test import SimpleTestCase

from config.settings import get_sqlite_path, load_dotenv_file, parse_bool_env, parse_csv_env


class SettingsConfigTests(SimpleTestCase):
    def test_parse_bool_env_defaults_to_false_when_missing_or_empty(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(parse_bool_env("DEBUG", default=False))

        with patch.dict(os.environ, {"DEBUG": "   "}, clear=True):
            self.assertFalse(parse_bool_env("DEBUG", default=False))

    def test_parse_bool_env_truthy_and_falsy_values(self):
        for truthy in ("1", "true", "TRUE", "True", "yes", "on"):
            with patch.dict(os.environ, {"DEBUG": truthy}, clear=True):
                self.assertTrue(parse_bool_env("DEBUG", default=False))

        for falsy in ("0", "false", "FALSE", "no", "off", "random"):
            with patch.dict(os.environ, {"DEBUG": falsy}, clear=True):
                self.assertFalse(parse_bool_env("DEBUG", default=False))

    def test_parse_csv_env_for_allowed_hosts_and_cors(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(parse_csv_env("ALLOWED_HOSTS", default=[]), [])
            self.assertEqual(
                parse_csv_env("ALLOWED_HOSTS", default=["localhost"]),
                ["localhost"],
            )

        with patch.dict(
            os.environ,
            {
                "ALLOWED_HOSTS": " api.example.com , localhost , ",
                "CORS_ALLOWED_ORIGINS": "http://localhost:3000, https://app.example.com",
            },
            clear=True,
        ):
            self.assertEqual(
                parse_csv_env("ALLOWED_HOSTS"),
                ["api.example.com", "localhost"],
            )
            self.assertEqual(
                parse_csv_env("CORS_ALLOWED_ORIGINS"),
                ["http://localhost:3000", "https://app.example.com"],
            )

    def test_sqlite_path_custom_and_fallback(self):
        fake_base = Path("/fake/project")
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(get_sqlite_path(fake_base), fake_base / "db.sqlite3")

        with patch.dict(os.environ, {"SQLITE_PATH": "/data/sistema_ponto.sqlite3"}, clear=True):
            self.assertEqual(get_sqlite_path(fake_base), Path("/data/sistema_ponto.sqlite3"))

    def test_logging_uses_stream_handler_to_stdout(self):
        stdout_handler = django_settings.LOGGING["handlers"]["stdout"]
        self.assertEqual(stdout_handler["class"], "logging.StreamHandler")
        self.assertIs(stdout_handler["stream"], sys.stdout)
        self.assertIn("stdout", django_settings.LOGGING["root"]["handlers"])

    def test_timezone_and_cors_middleware_order(self):
        self.assertTrue(django_settings.USE_TZ)
        self.assertEqual(django_settings.TIME_ZONE, "UTC")
        self.assertIn("corsheaders", django_settings.INSTALLED_APPS)

        cors_idx = django_settings.MIDDLEWARE.index("corsheaders.middleware.CorsMiddleware")
        common_idx = django_settings.MIDDLEWARE.index("django.middleware.common.CommonMiddleware")
        self.assertLess(cors_idx, common_idx)

    def test_load_dotenv_file_loads_values_without_overwriting_existing_env(self):
        with TemporaryDirectory() as tmpdir:
            env_file = Path(tmpdir) / ".env"
            env_file.write_text(
                "# comentario\n"
                "SECRET_KEY='from-dotenv'\n"
                'DEBUG="True"\n'
                "export ALLOWED_HOSTS=localhost,127.0.0.1\n"
                "INVALID_LINE\n",
                encoding="utf-8",
            )
            with patch.dict(os.environ, {"SECRET_KEY": "from-shell"}, clear=True):
                load_dotenv_file(env_file)
                self.assertEqual(os.environ["SECRET_KEY"], "from-shell")
                self.assertEqual(os.environ["DEBUG"], "True")
                self.assertEqual(os.environ["ALLOWED_HOSTS"], "localhost,127.0.0.1")

    def test_load_dotenv_file_ignores_missing_file(self):
        with TemporaryDirectory() as tmpdir:
            missing_file = Path(tmpdir) / ".env"
            with patch.dict(os.environ, {}, clear=True):
                load_dotenv_file(missing_file)
                self.assertEqual(os.environ, {})
