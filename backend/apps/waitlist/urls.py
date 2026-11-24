from rest_framework.routers import DefaultRouter

from apps.waitlist.views import WaitlistEntryViewSet

router = DefaultRouter()
router.register("", WaitlistEntryViewSet, basename="waitlist-entry")

urlpatterns = router.urls
