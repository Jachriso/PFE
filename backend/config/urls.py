from django.conf import settings
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from wagtail.admin import urls as wagtailadmin_urls
from wagtail.documents import urls as wagtaildocs_urls


def index(request):
    """Small landing page of the backend, so that http://localhost:8000/ is not a 404."""
    return JsonResponse(
        {
            "name": "Cabas API",
            "api_docs": request.build_absolute_uri("/api/docs/"),
            "back_office": request.build_absolute_uri("/cms/"),
            "frontend": settings.FRONTEND_URL,
        }
    )


urlpatterns = [
    path("", index),
    # Back-office (team / administrators): Wagtail
    path("cms/", include(wagtailadmin_urls)),
    path("documents/", include(wagtaildocs_urls)),
    path("django-admin/", admin.site.urls),
    # Accounts (JSON API of django-allauth, used by the web app and the mobile app)
    path("_allauth/", include("allauth.headless.urls")),
    # Cabas API + OpenAPI schema (used to generate the TypeScript client)
    path("api/", include("config.api_urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="api-docs"),
]

if settings.DEBUG:
    from django.conf.urls.static import static
    from django.contrib.staticfiles.urls import staticfiles_urlpatterns

    urlpatterns += staticfiles_urlpatterns()
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
