from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

# Each app is mounted at its own root prefix; there is no shared api/v1 prefix.
urlpatterns = [
    # The admin site's catch-all view would swallow these paths and redirect
    # them to its login page, so the admin API has to be matched first.
    path("admin/", include("apps.roasteries.admin_urls")),
    path("admin/", include("apps.cafes.admin_urls")),
    path("admin/", include("apps.marketplace.admin_urls")),
    path("admin/", admin.site.urls),
    path("", include("apps.accounts.urls")),
    path("roastery/", include("apps.roasteries.urls")),
    path("cafe/", include("apps.cafes.urls")),
    path("public/", include("apps.cafes.public_urls")),
    path("cafe/", include("apps.commerce.cafe_urls")),
    path("cafe/", include("apps.finance.urls")),
    path("commerce/", include("apps.commerce.urls")),
    path("market/", include("apps.roasteries.public_urls")),
    path("market/", include("apps.roasteries.buyer_urls")),
    path("manufacturer/", include("apps.manufacturers.urls")),
    path("", include("apps.manufacturers.invitation_urls")),
    path("", include("apps.marketplace.urls")),
    path("", include("apps.leads.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
