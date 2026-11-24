from django.urls import include, path

urlpatterns = [
    path('api/auth/token/', include('apps.accounts.token_urls')),
    path('api/accounts/', include('apps.accounts.urls')),
    path('api/beds/', include('apps.beds.urls')),
    path('api/waitlist/', include('apps.waitlist.urls')),
]
