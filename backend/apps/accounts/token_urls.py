from django.urls import path

from apps.accounts.views import PublicTokenObtainPairView, PublicTokenRefreshView

urlpatterns = [
    path(
        "",
        PublicTokenObtainPairView.as_view(),
        name="token_obtain_pair",
    ),
    path(
        "refresh/",
        PublicTokenRefreshView.as_view(),
        name="token_refresh",
    ),
]
