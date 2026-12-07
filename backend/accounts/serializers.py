from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from catalogue.models import Allergen, Diet, Tag
from ordering.models import CollectionPoint, DeliveryMode

from .models import StudentProfile, User


class ChoiceSerializer(serializers.Serializer):
    value = serializers.CharField()
    label = serializers.CharField()


class AllergenSerializer(serializers.ModelSerializer):
    class Meta:
        model = Allergen
        fields = ["id", "code", "name"]


class TagSerializer(serializers.ModelSerializer):
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)

    class Meta:
        model = Tag
        fields = ["id", "slug", "name", "kind", "kind_label"]


class CollectionPointSerializer(serializers.ModelSerializer):
    class Meta:
        model = CollectionPoint
        fields = [
            "id", "name", "kind", "address", "postal_code", "city", "latitude", "longitude",
            "opening_hours", "instructions", "has_fridge",
        ]


class OptionsSerializer(serializers.Serializer):
    diets = ChoiceSerializer(many=True)
    delivery_modes = ChoiceSerializer(many=True)
    allergens = AllergenSerializer(many=True)
    tags = TagSerializer(many=True)
    collection_points = CollectionPointSerializer(many=True)


class ProviderBriefSerializer(serializers.Serializer):
    """The caterer a user works for, with the contact details shown on their profile page
    (read-only: the team edits them in the back-office). Internal notes are not exposed."""

    id = serializers.IntegerField()
    name = serializers.CharField()
    contact_name = serializers.CharField(allow_blank=True)
    email = serializers.CharField(allow_blank=True)
    phone = serializers.CharField(allow_blank=True)
    address = serializers.CharField(allow_blank=True)


# Path of the back-office. Relative on purpose: the app and the back-office are served from the
# same address (Vite proxy in development, one domain in production), so the session cookie of
# the app also opens the back-office. An absolute URL built from the request pointed to another
# host in development (127.0.0.1:8000 instead of localhost:5173) and asked to log in again.
ADMIN_PATH = "/cms/"


class MeSerializer(serializers.ModelSerializer):
    role = serializers.ChoiceField(choices=["student", "provider", "admin"], read_only=True)
    profile_completed = serializers.SerializerMethodField()
    providers = serializers.SerializerMethodField()
    admin_url = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "email", "first_name", "last_name", "role", "profile_completed", "providers", "admin_url"]
        read_only_fields = ["id", "email"]

    def get_profile_completed(self, user) -> bool:
        profile = getattr(user, "student_profile", None)
        return bool(profile and profile.onboarding_completed)

    @extend_schema_field(ProviderBriefSerializer(many=True))
    def get_providers(self, user):
        return ProviderBriefSerializer(user.providers.all(), many=True).data

    def get_admin_url(self, user) -> str | None:
        """Path of the back-office for the team ("/cms/"), null for the other roles."""
        return ADMIN_PATH if user.is_cabas_admin else None


class StudentProfileSerializer(serializers.ModelSerializer):
    first_name = serializers.CharField(source="user.first_name", required=False, allow_blank=True, max_length=150)
    last_name = serializers.CharField(source="user.last_name", required=False, allow_blank=True, max_length=150)
    diet = serializers.ChoiceField(choices=Diet.choices, required=False)
    delivery_mode = serializers.ChoiceField(choices=DeliveryMode.choices, required=False)
    allergens = serializers.PrimaryKeyRelatedField(many=True, queryset=Allergen.objects.all(), required=False)
    liked_tags = serializers.PrimaryKeyRelatedField(many=True, queryset=Tag.objects.all(), required=False)
    collection_point = serializers.PrimaryKeyRelatedField(
        queryset=CollectionPoint.objects.filter(is_active=True), allow_null=True, required=False
    )
    budget_per_meal = serializers.DecimalField(max_digits=6, decimal_places=2, read_only=True)
    meals_per_week = serializers.IntegerField(read_only=True)

    class Meta:
        model = StudentProfile
        fields = [
            "first_name", "last_name", "school", "phone", "diet", "allergens", "liked_tags",
            "weekly_budget", "dishes_per_week", "meals_per_week", "budget_per_meal", "delivery_mode", "collection_point",
            "address_line", "postal_code", "city", "latitude", "longitude", "onboarding_completed",
        ]
        read_only_fields = ["onboarding_completed"]

    def _current(self, attrs, name):
        if name in attrs:
            return attrs[name]
        return getattr(self.instance, name, None) if self.instance else None

    def validate(self, attrs):
        mode = self._current(attrs, "delivery_mode") or DeliveryMode.PICKUP
        if mode == DeliveryMode.PICKUP and not self._current(attrs, "collection_point"):
            raise serializers.ValidationError({"collection_point": "Choisissez un point relais."})
        if mode == DeliveryMode.HOME:
            missing = {
                name: "Champ obligatoire pour la livraison à domicile."
                for name in ("address_line", "postal_code", "city")
                if not (self._current(attrs, name) or "").strip()
            }
            if missing:
                raise serializers.ValidationError(missing)
        return attrs

    def update(self, instance, validated_data):
        user_data = validated_data.pop("user", {})
        if user_data:
            for key, value in user_data.items():
                setattr(instance.user, key, value.strip())
            instance.user.save(update_fields=list(user_data))
        instance = super().update(instance, validated_data)
        if not instance.onboarding_completed:
            instance.onboarding_completed = True
            instance.save(update_fields=["onboarding_completed", "updated_at"])
        return instance
