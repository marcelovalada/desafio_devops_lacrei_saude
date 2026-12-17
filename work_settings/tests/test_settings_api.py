import uuid
from decimal import Decimal

from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from users.models import User
from work_settings.models import Settings


class WorkSettingsAPITests(APITestCase):
    url = "/api/admin/settings"

    def setUp(self):
        self.admin = User.objects.create_user(
            email="admin@example.com",
            name="Admin",
            password="adminpassword",
            role=User.Role.ADMIN,
        )
        self.employee = User.objects.create_user(
            email="employee@example.com",
            name="Employee",
            password="emppassword",
            role=User.Role.EMPLOYEE,
        )

    def _authenticate(self, user: User) -> None:
        token = str(RefreshToken.for_user(user).access_token)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def test_anonymous_cannot_access_settings(self):
        self.assertEqual(self.client.get(self.url).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(
            self.client.put(
                self.url,
                {"workday_hours": "8.00", "overtime_rate": "1.50"},
                format="json",
            ).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.client.patch(
                self.url,
                {"workday_hours": "7.50"},
                format="json",
            ).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_employee_is_forbidden_from_accessing_settings(self):
        self._authenticate(self.employee)

        self.assertEqual(self.client.get(self.url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.put(
                self.url,
                {"workday_hours": "8.00", "overtime_rate": "1.50"},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.patch(
                self.url,
                {"workday_hours": "7.50"},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_admin_get_creates_default_singleton(self):
        self._authenticate(self.admin)
        self.assertEqual(Settings.objects.count(), 0)

        first_response = self.client.get(self.url)
        self.assertEqual(first_response.status_code, status.HTTP_200_OK)
        body = first_response.json()
        self.assertEqual(set(body.keys()), {"id", "workday_hours", "overtime_rate", "updated_at"})
        uuid.UUID(body["id"])
        self.assertEqual(body["workday_hours"], "8.00")
        self.assertEqual(body["overtime_rate"], "1.50")
        self.assertTrue(body["updated_at"].endswith("Z"))
        self.assertEqual(Settings.objects.count(), 1)

        second_response = self.client.get(self.url)
        self.assertEqual(second_response.status_code, status.HTTP_200_OK)
        self.assertEqual(second_response.json()["id"], body["id"])
        self.assertEqual(Settings.objects.count(), 1)

    def test_admin_put_and_patch_update_singleton(self):
        self._authenticate(self.admin)

        put_response = self.client.put(
            self.url,
            {"workday_hours": "7.50", "overtime_rate": "2.00"},
            format="json",
        )
        self.assertEqual(put_response.status_code, status.HTTP_200_OK)
        put_body = put_response.json()
        self.assertEqual(put_body["workday_hours"], "7.50")
        self.assertEqual(put_body["overtime_rate"], "2.00")
        self.assertEqual(Settings.objects.count(), 1)

        patch_response = self.client.patch(
            self.url,
            {"overtime_rate": "1.75"},
            format="json",
        )
        self.assertEqual(patch_response.status_code, status.HTTP_200_OK)
        patch_body = patch_response.json()
        self.assertEqual(patch_body["id"], put_body["id"])
        self.assertEqual(patch_body["workday_hours"], "7.50")
        self.assertEqual(patch_body["overtime_rate"], "1.75")
        self.assertEqual(Settings.objects.count(), 1)

        persisted = Settings.objects.get(id=patch_body["id"])
        self.assertEqual(persisted.workday_hours, Decimal("7.50"))
        self.assertEqual(persisted.overtime_rate, Decimal("1.75"))

    def test_admin_rejects_invalid_numeric_values_and_incomplete_put(self):
        self._authenticate(self.admin)

        invalid_payloads = [
            {"workday_hours": "0.00", "overtime_rate": "1.50"},
            {"workday_hours": "-4.00", "overtime_rate": "1.50"},
            {"workday_hours": "25.00", "overtime_rate": "1.50"},
            {"workday_hours": "8.00", "overtime_rate": "0.50"},
            {"workday_hours": "8.00", "overtime_rate": "11.00"},
        ]
        for payload in invalid_payloads:
            response = self.client.put(self.url, payload, format="json")
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        incomplete_put = self.client.put(self.url, {"workday_hours": "8.00"}, format="json")
        self.assertEqual(incomplete_put.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("overtime_rate", incomplete_put.json())
