from django.urls import path

from .views import CsrfView, MeView, OptionsView, ProfileView

urlpatterns = [
    path("csrf/", CsrfView.as_view(), name="csrf"),
    path("options/", OptionsView.as_view(), name="options"),
    path("me/", MeView.as_view(), name="me"),
    path("me/profile/", ProfileView.as_view(), name="me-profile"),
]
