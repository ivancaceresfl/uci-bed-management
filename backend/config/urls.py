from django.urls import include, path

urlpatterns = [
    path('api/auth/token/', include('apps.accounts.token_urls')),
    path('api/accounts/', include('apps.accounts.urls')),
    path('api/beds/', include('apps.beds.urls')),
    path('api/waitlist/', include('apps.waitlist.urls')),
    path('api/clinical/', include('apps.clinical.urls')),
    path('api/lab/', include('apps.lab.urls')),
    path('api/nursing/', include('apps.nursing.urls')),
    path('api/housekeeping/', include('apps.housekeeping.urls')),
    path('api/notifications/', include('apps.notifications.urls')),
]
