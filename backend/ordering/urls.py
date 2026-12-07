from django.urls import path
from rest_framework.routers import SimpleRouter

from .views import (
    AdminSummaryView,
    OrderViewSet,
    ProviderExportView,
    ProviderLineStatusView,
    ProviderMarkReadyView,
    ProviderMenuListView,
    ProviderProductionView,
    ProviderScheduleView,
    RatingViewSet,
    WeekView,
)

router = SimpleRouter()
router.register("orders", OrderViewSet, basename="order")
router.register("ratings", RatingViewSet, basename="rating")

urlpatterns = [
    # Student
    path("week/", WeekView.as_view(), name="week"),
    # Caterer
    path("provider/menus/", ProviderMenuListView.as_view(), name="provider-menus"),
    path("provider/menus/<int:pk>/production/", ProviderProductionView.as_view(), name="provider-production"),
    path("provider/menus/<int:pk>/schedule/", ProviderScheduleView.as_view(), name="provider-schedule"),
    path("provider/menus/<int:pk>/mark-ready/", ProviderMarkReadyView.as_view(), name="provider-mark-ready"),
    path("provider/menus/<int:pk>/export/", ProviderExportView.as_view(), name="provider-export"),
    path("provider/lines/<int:pk>/status/", ProviderLineStatusView.as_view(), name="provider-line-status"),
    # Team
    path("admin/summary/", AdminSummaryView.as_view(), name="admin-summary"),
    *router.urls,
]
