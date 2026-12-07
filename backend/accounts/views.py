from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from catalogue.models import Allergen, Diet, Tag
from ordering.models import CollectionPoint, DeliveryMode

from .models import get_profile
from .permissions import IsStudent
from .serializers import MeSerializer, OptionsSerializer, StudentProfileSerializer


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfView(APIView):
    """Sets the csrftoken cookie. The web app calls it once at start-up."""

    permission_classes = [AllowAny]

    @extend_schema(
        responses=inline_serializer("CsrfResponse", {"detail": serializers.CharField()}),
        summary="Pose le cookie CSRF (appli web)",
    )
    def get(self, request):
        return Response({"detail": "ok"})


class OptionsView(APIView):
    """Everything the profile form needs: diets, allergens, tastes, collection points."""

    permission_classes = [AllowAny]

    @extend_schema(responses=OptionsSerializer, summary="Listes de choix du profil")
    def get(self, request):
        data = {
            "diets": [{"value": v, "label": label} for v, label in Diet.choices],
            "delivery_modes": [{"value": v, "label": label} for v, label in DeliveryMode.choices],
            "allergens": Allergen.objects.all(),
            "tags": Tag.objects.all(),
            "collection_points": CollectionPoint.objects.filter(is_active=True),
        }
        return Response(OptionsSerializer(data).data)


class MeView(APIView):
    """The connected account, whatever its role. The app reads `role` to choose what to show."""

    @extend_schema(responses=MeSerializer, summary="Compte connecté")
    def get(self, request):
        return Response(MeSerializer(request.user, context={"request": request}).data)

    @extend_schema(request=MeSerializer, responses=MeSerializer, summary="Modifier nom et prénom")
    def patch(self, request):
        serializer = MeSerializer(request.user, data=request.data, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class ProfileView(APIView):
    """Preferences of the student, reused every week. Students only: a caterer or an
    administrator does not order, so they have no student profile (403)."""

    permission_classes = [IsAuthenticated, IsStudent]

    @extend_schema(responses=StudentProfileSerializer, summary="Profil et préférences")
    def get(self, request):
        return Response(StudentProfileSerializer(get_profile(request.user)).data)

    @extend_schema(request=StudentProfileSerializer, responses=StudentProfileSerializer, summary="Enregistrer le profil")
    def put(self, request):
        return self._save(request, partial=False)

    @extend_schema(request=StudentProfileSerializer, responses=StudentProfileSerializer, summary="Modifier le profil")
    def patch(self, request):
        return self._save(request, partial=True)

    def _save(self, request, partial):
        serializer = StudentProfileSerializer(get_profile(request.user), data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
