"""Role-based access control permissions for sistema_ponto."""

from rest_framework.permissions import BasePermission

from users.models import User


class IsAdminRole(BasePermission):
    """Allows access only to authenticated users with role == 'admin'."""

    message = "Acesso restrito a administradores."

    def has_permission(self, request, view) -> bool:
        user = getattr(request, "user", None)
        return bool(user and user.is_authenticated and user.role == User.Role.ADMIN)
