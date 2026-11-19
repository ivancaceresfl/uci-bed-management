from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import MethodNotAllowed
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from apps.accounts.choices import UserRole
from apps.accounts.models import User
from apps.accounts.permissions import IsAdministrator
from apps.accounts.serializers import (
    ActiveUserTokenRefreshSerializer,
    CurrentUserSerializer,
    UserCreateSerializer,
    UserReadSerializer,
    UserUpdateSerializer,
)


class PublicTokenObtainPairView(TokenObtainPairView):
    authentication_classes = ()
    permission_classes = (AllowAny,)


class PublicTokenRefreshView(TokenRefreshView):
    authentication_classes = ()
    permission_classes = (AllowAny,)
    serializer_class = ActiveUserTokenRefreshSerializer


class RoleListAPIView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request):
        return Response(
            [{"value": value, "label": label} for value, label in UserRole.choices]
        )


class CurrentUserAPIView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request):
        return Response(CurrentUserSerializer(request.user).data)


class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all().order_by("username")
    permission_classes = (IsAuthenticated, IsAdministrator)

    def get_serializer_class(self):
        if self.action == "create":
            return UserCreateSerializer
        if self.action in ("update", "partial_update"):
            return UserUpdateSerializer
        return UserReadSerializer

    def destroy(self, request, *args, **kwargs):
        raise MethodNotAllowed("DELETE")

    @action(detail=True, methods=("post",), url_path="deactivate")
    def deactivate(self, request, pk=None):
        user = self.get_object()
        if user.pk == request.user.pk:
            return Response(
                {"detail": "No puede desactivar su propia cuenta."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user.is_active = False
        user.save(update_fields=("is_active", "updated_at"))
        return Response(UserReadSerializer(user).data)

    @action(detail=True, methods=("post",), url_path="activate")
    def activate(self, request, pk=None):
        user = self.get_object()
        if not user.is_active:
            user.is_active = True
            user.save(update_fields=("is_active", "updated_at"))
        return Response(UserReadSerializer(user).data)
