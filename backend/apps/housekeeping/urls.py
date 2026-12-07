from rest_framework.routers import DefaultRouter

from apps.housekeeping.views import BedTaskViewSet

router = DefaultRouter()
router.register("tasks", BedTaskViewSet, basename="housekeeping-task")

urlpatterns = router.urls
