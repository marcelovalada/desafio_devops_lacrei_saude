from datetime import UTC, datetime

from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from punch_clock.services import register_punch
from users.models import User


def utc_dt(year: int, month: int, day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=UTC)


class PunchClockAPITests(APITestCase):
    punch_url = "/api/punch-clock"
    history_url = "/api/punch-clock/history"

    def setUp(self):
        self.employee_a = User.objects.create_user(
            email="alice@example.com",
            name="Alice",
            password="password123",
            role=User.Role.EMPLOYEE,
        )
        self.employee_b = User.objects.create_user(
            email="bob@example.com",
            name="Bob",
            password="password123",
            role=User.Role.EMPLOYEE,
        )

    def _authenticate(self, user: User) -> None:
        token = str(RefreshToken.for_user(user).access_token)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def test_unauthenticated_requests_return_401(self):
        self.assertEqual(
            self.client.post(self.punch_url, {"type": "check-in"}, format="json").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.client.get(self.history_url).status_code, status.HTTP_401_UNAUTHORIZED
        )

    def test_checkin_then_checkout_succeeds_with_utc_iso_timestamp(self):
        self._authenticate(self.employee_a)

        checkin_resp = self.client.post(self.punch_url, {"type": "check-in"}, format="json")
        self.assertEqual(checkin_resp.status_code, status.HTTP_201_CREATED)
        checkin_body = checkin_resp.json()
        self.assertEqual(checkin_body["message"], "Ponto registrado com sucesso")
        self.assertTrue(checkin_body["timestamp"].endswith("Z"))

        checkout_resp = self.client.post(self.punch_url, {"type": "check-out"}, format="json")
        self.assertEqual(checkout_resp.status_code, status.HTTP_201_CREATED)
        checkout_body = checkout_resp.json()
        self.assertEqual(checkout_body["message"], "Ponto registrado com sucesso")
        self.assertTrue(checkout_body["timestamp"].endswith("Z"))

    def test_state_machine_rejects_invalid_sequences_with_400(self):
        self._authenticate(self.employee_a)

        # check-out without check-in -> 400
        orphan_checkout = self.client.post(self.punch_url, {"type": "check-out"}, format="json")
        self.assertEqual(orphan_checkout.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("detail", orphan_checkout.json())

        # first check-in -> 201
        first_checkin = self.client.post(self.punch_url, {"type": "check-in"}, format="json")
        self.assertEqual(first_checkin.status_code, status.HTTP_201_CREATED)

        # duplicate check-in -> 400
        dup_checkin = self.client.post(self.punch_url, {"type": "check-in"}, format="json")
        self.assertEqual(dup_checkin.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("detail", dup_checkin.json())

        # check-out -> 201
        checkout = self.client.post(self.punch_url, {"type": "check-out"}, format="json")
        self.assertEqual(checkout.status_code, status.HTTP_201_CREATED)

        # second check-out -> 400
        dup_checkout = self.client.post(self.punch_url, {"type": "check-out"}, format="json")
        self.assertEqual(dup_checkout.status_code, status.HTTP_400_BAD_REQUEST)

        # invalid type -> 400
        invalid_type = self.client.post(self.punch_url, {"type": "break"}, format="json")
        self.assertEqual(invalid_type.status_code, status.HTTP_400_BAD_REQUEST)

    def test_history_isolates_user_data_and_supports_filters(self):
        register_punch(
            user=self.employee_a, punch_type="check-in", timestamp=utc_dt(2024, 11, 21, 8, 0)
        )
        register_punch(
            user=self.employee_a, punch_type="check-out", timestamp=utc_dt(2024, 11, 21, 17, 0)
        )
        register_punch(
            user=self.employee_a, punch_type="check-in", timestamp=utc_dt(2024, 11, 25, 9, 0)
        )

        # Employee B punches should never appear in Employee A's history
        register_punch(
            user=self.employee_b, punch_type="check-in", timestamp=utc_dt(2024, 11, 21, 10, 0)
        )
        register_punch(
            user=self.employee_b, punch_type="check-out", timestamp=utc_dt(2024, 11, 21, 18, 0)
        )

        self._authenticate(self.employee_a)

        all_resp = self.client.get(self.history_url)
        self.assertEqual(all_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(
            all_resp.json(),
            [
                {
                    "date": "2024-11-21",
                    "check-in": "08:00",
                    "check-out": "17:00",
                    "hours_worked": 9,
                },
                {
                    "date": "2024-11-25",
                    "check-in": "09:00",
                    "check-out": None,
                    "hours_worked": 0,
                },
            ],
        )

        filtered = self.client.get(
            self.history_url,
            {"startDate": "2024-11-21", "endDate": "2024-11-21"},
        )
        self.assertEqual(filtered.status_code, status.HTTP_200_OK)
        self.assertEqual(len(filtered.json()), 1)
        self.assertEqual(filtered.json()[0]["date"], "2024-11-21")

        by_week = self.client.get(
            self.history_url,
            {"period": "week", "date": "2024-11-25"},
        )
        self.assertEqual(by_week.status_code, status.HTTP_200_OK)
        self.assertEqual([item["date"] for item in by_week.json()], ["2024-11-25"])

        invalid_range = self.client.get(
            self.history_url,
            {"startDate": "2024-11-25", "endDate": "2024-11-21"},
        )
        self.assertEqual(invalid_range.status_code, status.HTTP_400_BAD_REQUEST)
