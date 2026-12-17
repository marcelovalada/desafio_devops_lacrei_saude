from datetime import UTC, datetime

from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from punch_clock.services import register_punch
from users.models import User


def utc_dt(year: int, month: int, day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=UTC)


class AdminReportsAPITests(APITestCase):
    url = "/api/admin/reports"

    def setUp(self):
        self.admin = User.objects.create_user(
            email="admin@example.com",
            name="Admin",
            password="adminpassword",
            role=User.Role.ADMIN,
        )
        self.fulano = User.objects.create_user(
            email="fulano@example.com",
            name="Fulano da Silva",
            password="password123",
            role=User.Role.EMPLOYEE,
        )
        self.ciclana = User.objects.create_user(
            email="ciclana@example.com",
            name="Ciclana Machado",
            password="password123",
            role=User.Role.EMPLOYEE,
        )

        # Fulano: 9h on 2024-11-21 + 8h overnight starting 2024-11-22 -> 17h
        register_punch(
            user=self.fulano, punch_type="check-in", timestamp=utc_dt(2024, 11, 21, 8, 0)
        )
        register_punch(
            user=self.fulano, punch_type="check-out", timestamp=utc_dt(2024, 11, 21, 17, 0)
        )
        register_punch(
            user=self.fulano, punch_type="check-in", timestamp=utc_dt(2024, 11, 22, 22, 0)
        )
        register_punch(
            user=self.fulano, punch_type="check-out", timestamp=utc_dt(2024, 11, 23, 6, 0)
        )

        # Ciclana: 8.5h on 2024-11-21 + open check-in on 2024-11-22 (0h) -> 8.5h
        register_punch(
            user=self.ciclana, punch_type="check-in", timestamp=utc_dt(2024, 11, 21, 9, 0)
        )
        register_punch(
            user=self.ciclana, punch_type="check-out", timestamp=utc_dt(2024, 11, 21, 17, 30)
        )
        register_punch(
            user=self.ciclana, punch_type="check-in", timestamp=utc_dt(2024, 11, 22, 10, 0)
        )

        # Out-of-range punch for Fulano on 2024-12-01 (must not be counted)
        register_punch(user=self.fulano, punch_type="check-in", timestamp=utc_dt(2024, 12, 1, 8, 0))
        register_punch(
            user=self.fulano, punch_type="check-out", timestamp=utc_dt(2024, 12, 1, 16, 0)
        )

    def _authenticate(self, user: User) -> None:
        token = str(RefreshToken.for_user(user).access_token)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def test_permissions_block_anonymous_and_employee(self):
        params = {"startDate": "2024-11-21", "endDate": "2024-11-22"}
        self.assertEqual(
            self.client.get(self.url, params).status_code, status.HTTP_401_UNAUTHORIZED
        )

        self._authenticate(self.fulano)
        self.assertEqual(self.client.get(self.url, params).status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_report_json_returns_consolidated_hours_without_n_plus_one(self):
        self._authenticate(self.admin)

        with self.assertNumQueries(2):
            response = self.client.get(
                self.url,
                {"startDate": "2024-11-21", "endDate": "2024-11-22"},
            )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response["Content-Type"], "application/json")
        self.assertEqual(
            response.json(),
            {
                "total_hours": 25.5,
                "employees": [
                    {"name": "Ciclana Machado", "hours_worked": 8.5},
                    {"name": "Fulano da Silva", "hours_worked": 17},
                ],
            },
        )

    def test_admin_report_csv_via_export_format_and_accept_header(self):
        self._authenticate(self.admin)
        expected_csv = "name,hours_worked\nCiclana Machado,8.5\nFulano da Silva,17\nTOTAL,25.5\n"
        expected_disposition = 'attachment; filename="report_2024-11-21_2024-11-22.csv"'

        for query_params, headers in [
            ({"startDate": "2024-11-21", "endDate": "2024-11-22", "export": "csv"}, {}),
            ({"startDate": "2024-11-21", "endDate": "2024-11-22", "format": "csv"}, {}),
            ({"startDate": "2024-11-21", "endDate": "2024-11-22"}, {"HTTP_ACCEPT": "text/csv"}),
        ]:
            response = self.client.get(self.url, query_params, **headers)
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")
            self.assertEqual(response["Content-Disposition"], expected_disposition)
            self.assertEqual(response.content.decode("utf-8"), expected_csv)

    def test_admin_report_validates_required_and_ordered_dates_and_export(self):
        self._authenticate(self.admin)

        missing_start = self.client.get(self.url, {"endDate": "2024-11-22"})
        self.assertEqual(missing_start.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("startDate", missing_start.json())

        missing_end = self.client.get(self.url, {"startDate": "2024-11-21"})
        self.assertEqual(missing_end.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("endDate", missing_end.json())

        inverted = self.client.get(
            self.url,
            {"startDate": "2024-11-25", "endDate": "2024-11-21"},
        )
        self.assertEqual(inverted.status_code, status.HTTP_400_BAD_REQUEST)

        invalid_export = self.client.get(
            self.url,
            {"startDate": "2024-11-21", "endDate": "2024-11-22", "export": "pdf"},
        )
        self.assertEqual(invalid_export.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("export", invalid_export.json())
