from django.urls import path
from rest_framework.routers import SimpleRouter

from .views import (
    OrderViewSet,
    ProviderExportView,
    ProviderMenuListView,
    ProviderProductionView,
    RatingViewSet,
    WeekView,
)

router = SimpleRouter()
router.register("orders", OrderViewSet, basename="order")
router.register("ratings", RatingViewSet, basename="rating")

urlpatterns = [
    path("week/", WeekView.as_view(), name="week"),
    path("provider/menus/", ProviderMenuListView.as_view(), name="provider-menus"),
    path("provider/menus/<int:pk>/production/", ProviderProductionView.as_view(), name="provider-production"),
    path("provider/menus/<int:pk>/export/", ProviderExportView.as_view(), name="provider-export"),
    *router.urls,
]
