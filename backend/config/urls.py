from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

# Each app is mounted at its own root prefix; there is no shared api/v1 prefix.
urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("apps.accounts.urls")),
    path("roastery/", include("apps.roasteries.urls")),
    path("", include("apps.marketplace.urls")),
    path("", include("apps.leads.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
