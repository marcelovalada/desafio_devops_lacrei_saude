"""Custom User model for sistema_ponto."""

import uuid

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models


class UserManager(BaseUserManager):
    """Custom manager using normalized lowercase email as the unique identifier."""

    def create_user(
        self,
        email: str,
        name: str,
        password: str | None = None,
        role: str = "employee",
        **extra_fields,
    ):
        if not email or not email.strip():
            raise ValueError("O campo email é obrigatório.")
        if not name or not name.strip():
            raise ValueError("O campo name é obrigatório.")

        normalized_email = self.normalize_email(email).strip().lower()
        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("is_staff", False)

        user = self.model(
            email=normalized_email,
            name=name.strip(),
            role=role,
            **extra_fields,
        )
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(
        self,
        email: str,
        name: str,
        password: str | None = None,
        **extra_fields,
    ):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser precisa ter is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser precisa ter is_superuser=True.")

        return self.create_user(
            email=email,
            name=name,
            password=password,
            role=User.Role.ADMIN,
            **extra_fields,
        )


class User(AbstractBaseUser, PermissionsMixin):
    """Custom User entity with UUID primary key, email login and RBAC role."""

    class Role(models.TextChoices):
        EMPLOYEE = "employee", "Employee"
        ADMIN = "admin", "Admin"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=150)
    email = models.EmailField(max_length=254, unique=True, db_index=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.EMPLOYEE)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["name"]

    class Meta:
        ordering = ["name", "email"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(role__in=["employee", "admin"]),
                name="users_role_valid",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.email})"
