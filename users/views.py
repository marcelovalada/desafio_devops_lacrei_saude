"""Thin DRF views for user registration and JWT login."""

from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from users.serializers import (
    LoginInputSerializer,
    LoginOutputSerializer,
    UserRegisterInputSerializer,
    UserRegisterOutputSerializer,
)
from users.services import authenticate_user, register_user


class UserRegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request: Request) -> Response:
        input_serializer = UserRegisterInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        user = register_user(
            **input_serializer.validated_data,
            acting_user=request.user,
        )
        output_serializer = UserRegisterOutputSerializer(
            {"id": user.id, "message": "User created successfully"}
        )
        return Response(output_serializer.data, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get_authenticate_header(self, request: Request) -> str:
        return 'Bearer realm="api"'

    def post(self, request: Request) -> Response:
        input_serializer = LoginInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        auth_result = authenticate_user(**input_serializer.validated_data)
        output_serializer = LoginOutputSerializer(auth_result)
        return Response(output_serializer.data, status=status.HTTP_200_OK)
