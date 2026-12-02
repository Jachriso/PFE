"""All the routes of the Cabas API (mounted under /api/)."""
from django.urls import include, path

urlpatterns = [
    path("", include("accounts.urls")),
    path("", include("ordering.urls")),
    path("", include("cms.urls")),
]
