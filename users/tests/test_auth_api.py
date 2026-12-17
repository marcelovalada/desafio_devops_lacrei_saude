import uuid
from types import SimpleNamespace

from django.contrib.auth.models import AnonymousUser
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from users.models import User
from users.permissions import IsAdminRole


class UserAuthAPITests(APITestCase):
    register_url = "/api/users/register"
    login_url = "/api/auth/login"
    refresh_url = "/api/auth/refresh"

    def _login_and_get_token(self, email: str, password: str) -> str:
        response = self.client.post(
            self.login_url,
            {"email": email, "password": password},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return response.json()["token"]

    def test_register_employee_creates_user_with_uuid_and_hashed_password(self):
        payload = {
            "name": "Fulano da Silva",
            "email": "  Joao@Example.COM ",
            "password": "123456",
            "role": "employee",
        }
        response = self.client.post(self.register_url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        body = response.json()
        self.assertEqual(set(body.keys()), {"id", "message"})
        self.assertEqual(body["message"], "User created successfully")
        self.assertNotIn("password", body)

        parsed_uuid = uuid.UUID(body["id"])
        user = User.objects.get(id=parsed_uuid)
        self.assertEqual(user.name, "Fulano da Silva")
        self.assertEqual(user.email, "joao@example.com")
        self.assertEqual(user.role, User.Role.EMPLOYEE)
        self.assertNotEqual(user.password, "123456")
        self.assertTrue(user.check_password("123456"))

    def test_register_defaults_role_to_employee_when_omitted(self):
        response = self.client.post(
            self.register_url,
            {
                "name": "Maria Souza",
                "email": "maria@example.com",
                "password": "secret123",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(email="maria@example.com")
        self.assertEqual(user.role, User.Role.EMPLOYEE)

    def test_register_rejects_duplicate_email_case_insensitive(self):
        User.objects.create_user(
            email="joao@example.com",
            name="Joao",
            password="123456",
            role=User.Role.EMPLOYEE,
        )

        response = self.client.post(
            self.register_url,
            {
                "name": "Outro Joao",
                "email": "JOAO@EXAMPLE.COM",
                "password": "123456",
                "role": "employee",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.json())

    def test_register_rejects_invalid_payloads(self):
        short_password = self.client.post(
            self.register_url,
            {
                "name": "Curta",
                "email": "curta@example.com",
                "password": "123",
                "role": "employee",
            },
            format="json",
        )
        self.assertEqual(short_password.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password", short_password.json())

        invalid_role = self.client.post(
            self.register_url,
            {
                "name": "Papel Invalido",
                "email": "papel@example.com",
                "password": "123456",
                "role": "superadmin",
            },
            format="json",
        )
        self.assertEqual(invalid_role.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("role", invalid_role.json())

    def test_register_first_admin_bootstrap_is_allowed_publicly(self):
        response = self.client.post(
            self.register_url,
            {
                "name": "Admin Inicial",
                "email": "admin1@example.com",
                "password": "adminpassword",
                "role": "admin",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        admin = User.objects.get(email="admin1@example.com")
        self.assertEqual(admin.role, User.Role.ADMIN)

    def test_register_second_admin_blocked_for_anonymous_and_employee(self):
        User.objects.create_user(
            email="admin1@example.com",
            name="Admin 1",
            password="adminpassword",
            role=User.Role.ADMIN,
        )
        User.objects.create_user(
            email="emp@example.com",
            name="Employee",
            password="emppassword",
            role=User.Role.EMPLOYEE,
        )

        # Anonymous attempt -> 403
        anon_response = self.client.post(
            self.register_url,
            {
                "name": "Admin Invasor",
                "email": "admin2@example.com",
                "password": "password123",
                "role": "admin",
            },
            format="json",
        )
        self.assertEqual(anon_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(User.objects.filter(email="admin2@example.com").exists())

        # Authenticated employee attempt -> 403
        emp_token = self._login_and_get_token("emp@example.com", "emppassword")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {emp_token}")
        emp_response = self.client.post(
            self.register_url,
            {
                "name": "Admin Invasor 2",
                "email": "admin3@example.com",
                "password": "password123",
                "role": "admin",
            },
            format="json",
        )
        self.assertEqual(emp_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(User.objects.filter(email="admin3@example.com").exists())

    def test_register_second_admin_allowed_for_authenticated_admin(self):
        User.objects.create_user(
            email="admin1@example.com",
            name="Admin 1",
            password="adminpassword",
            role=User.Role.ADMIN,
        )
        admin_token = self._login_and_get_token("admin1@example.com", "adminpassword")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {admin_token}")

        response = self.client.post(
            self.register_url,
            {
                "name": "Admin 2",
                "email": "admin2@example.com",
                "password": "password123",
                "role": "admin",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        admin2 = User.objects.get(email="admin2@example.com")
        self.assertEqual(admin2.role, User.Role.ADMIN)

    def test_login_valid_returns_jwt_token_and_role_without_password(self):
        user = User.objects.create_user(
            email="joao@example.com",
            name="Joao",
            password="123456",
            role=User.Role.EMPLOYEE,
        )

        response = self.client.post(
            self.login_url,
            {"email": "JOAO@example.com", "password": "123456"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        self.assertEqual(set(body.keys()), {"token", "role"})
        self.assertEqual(body["role"], "employee")
        self.assertNotIn("password", body)

        decoded = AccessToken(body["token"])
        self.assertEqual(str(decoded["user_id"]), str(user.id))

    def test_login_invalid_credentials_or_inactive_user_returns_401(self):
        User.objects.create_user(
            email="joao@example.com",
            name="Joao",
            password="123456",
            role=User.Role.EMPLOYEE,
        )
        User.objects.create_user(
            email="inativo@example.com",
            name="Inativo",
            password="123456",
            role=User.Role.EMPLOYEE,
            is_active=False,
        )

        wrong_pwd = self.client.post(
            self.login_url,
            {"email": "joao@example.com", "password": "wrong"},
            format="json",
        )
        self.assertEqual(wrong_pwd.status_code, status.HTTP_401_UNAUTHORIZED)

        unknown_email = self.client.post(
            self.login_url,
            {"email": "naoexiste@example.com", "password": "123456"},
            format="json",
        )
        self.assertEqual(unknown_email.status_code, status.HTTP_401_UNAUTHORIZED)

        inactive_user = self.client.post(
            self.login_url,
            {"email": "inativo@example.com", "password": "123456"},
            format="json",
        )
        self.assertEqual(inactive_user.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_invalid_bearer_token_is_rejected(self):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer invalid.jwt.token")
        response = self.client.post(
            self.register_url,
            {
                "name": "Teste",
                "email": "teste@example.com",
                "password": "123456",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_token_refresh_endpoint(self):
        user = User.objects.create_user(
            email="refresh@example.com",
            name="Refresh User",
            password="123456",
            role=User.Role.EMPLOYEE,
        )
        refresh = RefreshToken.for_user(user)

        ok_response = self.client.post(
            self.refresh_url,
            {"refresh": str(refresh)},
            format="json",
        )
        self.assertEqual(ok_response.status_code, status.HTTP_200_OK)
        self.assertIn("access", ok_response.json())

        bad_response = self.client.post(
            self.refresh_url,
            {"refresh": "invalid-token"},
            format="json",
        )
        self.assertEqual(bad_response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_is_admin_role_permission(self):
        permission = IsAdminRole()
        admin = User.objects.create_user(
            email="perm_admin@example.com",
            name="Admin",
            password="123456",
            role=User.Role.ADMIN,
        )
        employee = User.objects.create_user(
            email="perm_emp@example.com",
            name="Employee",
            password="123456",
            role=User.Role.EMPLOYEE,
        )

        self.assertTrue(permission.has_permission(SimpleNamespace(user=admin), None))
        self.assertFalse(permission.has_permission(SimpleNamespace(user=employee), None))
        self.assertFalse(permission.has_permission(SimpleNamespace(user=AnonymousUser()), None))
