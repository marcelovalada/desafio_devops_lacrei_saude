"""Input and output serializers for user registration and JWT authentication."""

from rest_framework import serializers

from users.models import User


class UserRegisterInputSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150, required=True, allow_blank=False)
    email = serializers.EmailField(max_length=254, required=True)
    password = serializers.CharField(
        min_length=6,
        max_length=128,
        write_only=True,
        required=True,
        trim_whitespace=False,
    )
    role = serializers.ChoiceField(
        choices=User.Role.choices,
        default=User.Role.EMPLOYEE,
        required=False,
    )

    def validate_email(self, value: str) -> str:
        normalized = value.strip().lower()
        if User.objects.filter(email=normalized).exists():
            raise serializers.ValidationError("Já existe um usuário cadastrado com este e-mail.")
        return normalized


class UserRegisterOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    message = serializers.CharField()


class LoginInputSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254, required=True)
    password = serializers.CharField(
        write_only=True,
        required=True,
        trim_whitespace=False,
    )

    def validate_email(self, value: str) -> str:
        return value.strip().lower()


class LoginOutputSerializer(serializers.Serializer):
    token = serializers.CharField()
    role = serializers.CharField()
