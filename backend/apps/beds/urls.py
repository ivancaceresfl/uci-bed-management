from rest_framework.routers import DefaultRouter

from apps.beds.views import BedViewSet

router = DefaultRouter()
router.register("", BedViewSet, basename="bed")

urlpatterns = router.urls
