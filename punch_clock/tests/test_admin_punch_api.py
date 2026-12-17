import uuid
from datetime import UTC, datetime

from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from punch_clock.services import register_punch
from users.models import User


def utc_dt(year: int, month: int, day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=UTC)


class AdminPunchClockAPITests(APITestCase):
    url = "/api/admin/punch-clock"

    def setUp(self):
        self.admin = User.objects.create_user(
            email="admin@example.com",
            name="Admin",
            password="adminpassword",
            role=User.Role.ADMIN,
        )
        self.emp_1 = User.objects.create_user(
            email="fulano@example.com",
            name="Fulano da Silva",
            password="password123",
            role=User.Role.EMPLOYEE,
        )
        self.emp_2 = User.objects.create_user(
            email="ciclana@example.com",
            name="Ciclana Machado",
            password="password123",
            role=User.Role.EMPLOYEE,
        )
        self.emp_3 = User.objects.create_user(
            email="beltrano@example.com",
            name="Beltrano Lima",
            password="password123",
            role=User.Role.EMPLOYEE,
        )

        register_punch(user=self.emp_1, punch_type="check-in", timestamp=utc_dt(2024, 11, 21, 8, 0))
        register_punch(
            user=self.emp_1, punch_type="check-out", timestamp=utc_dt(2024, 11, 21, 17, 0)
        )
        register_punch(user=self.emp_2, punch_type="check-in", timestamp=utc_dt(2024, 11, 22, 9, 0))
        register_punch(
            user=self.emp_2, punch_type="check-out", timestamp=utc_dt(2024, 11, 22, 17, 30)
        )
        register_punch(
            user=self.emp_3, punch_type="check-in", timestamp=utc_dt(2024, 11, 23, 10, 0)
        )
        register_punch(
            user=self.emp_3, punch_type="check-out", timestamp=utc_dt(2024, 11, 23, 18, 0)
        )

    def _authenticate(self, user: User) -> None:
        token = str(RefreshToken.for_user(user).access_token)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def test_permissions_block_anonymous_and_employee(self):
        self.assertEqual(self.client.get(self.url).status_code, status.HTTP_401_UNAUTHORIZED)

        self._authenticate(self.emp_1)
        self.assertEqual(self.client.get(self.url).status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_lists_all_records_without_n_plus_one_queries(self):
        self._authenticate(self.admin)

        # 1 query for JWT user lookup + 1 query for PunchClock.select_related("user")
        with self.assertNumQueries(2):
            response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.json(),
            [
                {
                    "employee": "Fulano da Silva",
                    "date": "2024-11-21",
                    "check-in": "08:00",
                    "check-out": "17:00",
                    "hours_worked": 9,
                },
                {
                    "employee": "Ciclana Machado",
                    "date": "2024-11-22",
                    "check-in": "09:00",
                    "check-out": "17:30",
                    "hours_worked": 8.5,
                },
                {
                    "employee": "Beltrano Lima",
                    "date": "2024-11-23",
                    "check-in": "10:00",
                    "check-out": "18:00",
                    "hours_worked": 8,
                },
            ],
        )

    def test_admin_filters_by_employee_and_date_range(self):
        self._authenticate(self.admin)

        by_employee = self.client.get(self.url, {"employeeId": str(self.emp_2.id)})
        self.assertEqual(by_employee.status_code, status.HTTP_200_OK)
        self.assertEqual(len(by_employee.json()), 1)
        self.assertEqual(by_employee.json()[0]["employee"], "Ciclana Machado")

        by_dates = self.client.get(
            self.url,
            {"startDate": "2024-11-21", "endDate": "2024-11-22"},
        )
        self.assertEqual(by_dates.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["employee"] for item in by_dates.json()],
            ["Fulano da Silva", "Ciclana Machado"],
        )

    def test_admin_validates_query_params_and_missing_employee(self):
        self._authenticate(self.admin)

        invalid_uuid = self.client.get(self.url, {"employeeId": "not-a-uuid"})
        self.assertEqual(invalid_uuid.status_code, status.HTTP_400_BAD_REQUEST)

        missing_employee = self.client.get(self.url, {"employeeId": str(uuid.uuid4())})
        self.assertEqual(missing_employee.status_code, status.HTTP_404_NOT_FOUND)

        inverted_dates = self.client.get(
            self.url,
            {"startDate": "2024-11-25", "endDate": "2024-11-20"},
        )
        self.assertEqual(inverted_dates.status_code, status.HTTP_400_BAD_REQUEST)
