from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import MethodNotAllowed
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.housekeeping.permissions import CanOperateBedTasks, CanReadBedTasks
from apps.housekeeping.serializers import (
    BedTaskFinishSerializer,
    BedTaskReadSerializer,
    BedTaskStartSerializer,
    bed_task_read_serializer_for_role,
)
from apps.housekeeping.services import bed_task_queryset_for_role


class BedTaskViewSet(viewsets.GenericViewSet):
    permission_classes = (IsAuthenticated,)
    http_method_names = ("get", "post", "head", "options")

    def get_permissions(self):
        if self.action == "list":
            permission_classes = (IsAuthenticated, CanReadBedTasks)
        elif self.action in ("start", "finish"):
            permission_classes = (IsAuthenticated, CanOperateBedTasks)
        else:
            permission_classes = (IsAuthenticated,)
        return [permission() for permission in permission_classes]

    def get_serializer_class(self):
        if self.action == "start":
            return BedTaskStartSerializer
        if self.action == "finish":
            return BedTaskFinishSerializer
        return bed_task_read_serializer_for_role(
            getattr(self.request.user, "role", None)
        )

    def list(self, request, *args, **kwargs):
        tasks = bed_task_queryset_for_role(
            role=request.user.role,
            status=request.query_params.get("status"),
        )
        now = timezone.now()
        serializer_class = bed_task_read_serializer_for_role(request.user.role)
        return Response(
            serializer_class(
                tasks,
                many=True,
                context={"role": request.user.role, "now": now},
            ).data
        )

    def retrieve(self, request, *args, **kwargs):
        raise MethodNotAllowed("GET")

    def create(self, request, *args, **kwargs):
        raise MethodNotAllowed("POST")

    def update(self, request, *args, **kwargs):
        raise MethodNotAllowed("PUT")

    def partial_update(self, request, *args, **kwargs):
        raise MethodNotAllowed("PATCH")

    def destroy(self, request, *args, **kwargs):
        raise MethodNotAllowed("DELETE")

    def _run_action(self, request, pk, serializer_class):
        serializer = serializer_class(
            data=request.data,
            context={"request": request, "task_id": pk},
        )
        serializer.is_valid(raise_exception=True)
        task = serializer.save()
        return Response(
            BedTaskReadSerializer(
                task,
                context={"role": request.user.role, "now": timezone.now()},
            ).data
        )

    @action(detail=True, methods=("post",), url_path="start")
    def start(self, request, pk=None):
        return self._run_action(request, pk, BedTaskStartSerializer)

    @action(detail=True, methods=("post",), url_path="finish")
    def finish(self, request, pk=None):
        return self._run_action(request, pk, BedTaskFinishSerializer)
