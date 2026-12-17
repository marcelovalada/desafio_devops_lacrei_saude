"""Domain services for user registration and JWT authentication."""

from django.contrib.auth import authenticate
from django.db import transaction
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied, ValidationError
from rest_framework_simplejwt.tokens import RefreshToken

from users.models import User


def register_user(
    *,
    name: str,
    email: str,
    password: str,
    role: str = User.Role.EMPLOYEE,
    acting_user=None,
) -> User:
    """Create a user enforcing email normalization and admin bootstrap/creation policy."""
    normalized_email = email.strip().lower()

    with transaction.atomic():
        if role == User.Role.ADMIN:
            has_existing_admin = User.objects.filter(role=User.Role.ADMIN).exists()
            if has_existing_admin:
                is_acting_admin = bool(
                    acting_user
                    and acting_user.is_authenticated
                    and getattr(acting_user, "role", None) == User.Role.ADMIN
                )
                if not is_acting_admin:
                    raise PermissionDenied(
                        "Apenas administradores autenticados podem criar novos usuários admin."
                    )

        if User.objects.filter(email=normalized_email).exists():
            raise ValidationError({"email": ["Já existe um usuário cadastrado com este e-mail."]})

        return User.objects.create_user(
            email=normalized_email,
            name=name.strip(),
            password=password,
            role=role,
        )


def authenticate_user(*, email: str, password: str) -> dict[str, str]:
    """Authenticate a user by normalized email/password and return JWT access token and role."""
    normalized_email = email.strip().lower()
    user = authenticate(username=normalized_email, password=password)
    if user is None:
        raise AuthenticationFailed("Credenciais inválidas.")

    refresh = RefreshToken.for_user(user)
    return {
        "token": str(refresh.access_token),
        "role": user.role,
    }
