from unittest.mock import patch

from django.db import OperationalError
from django.test import TestCase, override_settings
from django.urls import reverse


class HealthCheckTests(TestCase):
    def test_healthz_reports_database_readiness(self):
        response = self.client.get(reverse("healthz"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    @patch("config.health.connection.cursor", side_effect=OperationalError("database offline"))
    def test_healthz_reports_database_failure_as_unavailable(self, _mock_cursor):
        response = self.client.get(reverse("healthz"))

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"status": "unavailable"})

    @override_settings(SECURE_SSL_REDIRECT=True, SECURE_REDIRECT_EXEMPT=[r"^healthz/$"])
    def test_healthz_is_exempt_from_https_redirect(self):
        response = self.client.get(reverse("healthz"))

        self.assertEqual(response.status_code, 200)

    def test_healthz_allows_only_get_requests(self):
        response = self.client.post(reverse("healthz"))

        self.assertEqual(response.status_code, 405)
