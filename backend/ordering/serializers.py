from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from accounts.serializers import AllergenSerializer, CollectionPointSerializer, TagSerializer
from catalogue.models import Dish

from .models import DeliveryMode, Issue, Order, OrderLine, Rating, WeeklyMenu


class DishSerializer(serializers.ModelSerializer):
    allergens = AllergenSerializer(many=True, read_only=True)
    tags = TagSerializer(many=True, read_only=True)
    image_url = serializers.SerializerMethodField()
    provider_name = serializers.CharField(source="provider.name", read_only=True)

    class Meta:
        model = Dish
        fields = [
            "id", "name", "description", "image_url", "provider_name", "price", "portion_grams",
            "calories_kcal", "proteins_g", "ingredients", "is_vegetarian", "is_vegan",
            "contains_pork", "is_halal", "allergens", "tags", "shelf_life_days", "reheating",
        ]

    def get_image_url(self, dish) -> str | None:
        if not dish.image:
            return None
        url = dish.image.get_rendition("fill-720x480|jpegquality-80").url
        request = self.context.get("request")
        return request.build_absolute_uri(url) if request else url


class MenuSerializer(serializers.ModelSerializer):
    label = serializers.CharField(source="__str__", read_only=True)
    provider_name = serializers.CharField(source="provider.name", read_only=True)
    is_open = serializers.BooleanField(read_only=True)

    class Meta:
        model = WeeklyMenu
        fields = [
            "id", "label", "title", "provider_name", "week_start", "order_deadline", "delivery_date",
            "delivery_window", "home_delivery_enabled", "home_delivery_fee", "status", "is_open", "notes",
        ]


class WeekItemSerializer(serializers.Serializer):
    menu_item_id = serializers.IntegerField(source="menu_item.id")
    unit_price = serializers.DecimalField(source="menu_item.unit_price", max_digits=6, decimal_places=2)
    dish = DishSerializer(source="menu_item.dish")
    rank = serializers.IntegerField()
    score = serializers.FloatField()
    match = serializers.FloatField(help_text="Proximité avec les goûts de l'étudiant (cosinus).")
    popularity = serializers.FloatField(help_text="Popularité du plat, entre 0 et 1.")
    compatible = serializers.BooleanField(help_text="Faux si le régime ou une allergie exclut le plat.")
    remaining = serializers.IntegerField(allow_null=True, help_text="Portions restantes, null = illimité.")
    reasons = serializers.ListField(child=serializers.CharField())
    warnings = serializers.ListField(child=serializers.CharField())
    my_rating = serializers.IntegerField(allow_null=True)
    avg_rating = serializers.FloatField(allow_null=True)
    ratings_count = serializers.IntegerField()


class BasketLineSerializer(serializers.Serializer):
    menu_item_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)


class BudgetSerializer(serializers.Serializer):
    weekly_budget = serializers.DecimalField(max_digits=6, decimal_places=2)
    meals_per_week = serializers.IntegerField()
    budget_per_meal = serializers.DecimalField(max_digits=6, decimal_places=2)


class OrderLineSerializer(serializers.ModelSerializer):
    menu_item_id = serializers.IntegerField(read_only=True)
    dish_id = serializers.IntegerField(read_only=True)
    line_total = serializers.DecimalField(max_digits=8, decimal_places=2, read_only=True)

    class Meta:
        model = OrderLine
        fields = ["id", "menu_item_id", "dish_id", "dish_name", "unit_price", "quantity", "line_total"]


class IssueSerializer(serializers.ModelSerializer):
    category_label = serializers.CharField(source="get_category_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Issue
        fields = ["id", "category", "category_label", "message", "status", "status_label", "admin_response", "created_at"]
        read_only_fields = ["status", "admin_response", "created_at"]


class TrackingSerializer(serializers.Serializer):
    code = serializers.ChoiceField(choices=["editable", "preparing", "today", "delivered", "cancelled"])
    label = serializers.CharField()


class OrderSerializer(serializers.ModelSerializer):
    menu = MenuSerializer(read_only=True)
    lines = OrderLineSerializer(many=True, read_only=True)
    issues = IssueSerializer(many=True, read_only=True)
    collection_point = CollectionPointSerializer(read_only=True)
    portions = serializers.IntegerField(read_only=True)
    payment_status_label = serializers.CharField(source="get_payment_status_display", read_only=True)
    delivery_mode_label = serializers.CharField(source="get_delivery_mode_display", read_only=True)
    tracking = serializers.SerializerMethodField()
    can_edit = serializers.SerializerMethodField()
    can_rate = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            "id", "menu", "status", "tracking", "delivery_mode", "delivery_mode_label", "collection_point",
            "delivery_address", "delivery_fee", "total", "portions", "payment_status", "payment_status_label",
            "student_note", "lines", "issues", "can_edit", "can_rate", "created_at", "updated_at",
        ]

    @extend_schema_field(TrackingSerializer)
    def get_tracking(self, order):
        code, label = order.tracking()
        return {"code": code, "label": label}

    def get_can_edit(self, order) -> bool:
        return order.status == Order.Status.CONFIRMED and order.menu.is_open

    def get_can_rate(self, order) -> bool:
        return order.is_delivered


class OrderWriteSerializer(serializers.Serializer):
    menu_id = serializers.IntegerField()
    lines = BasketLineSerializer(many=True)
    delivery_mode = serializers.ChoiceField(choices=DeliveryMode.choices)
    collection_point_id = serializers.IntegerField(required=False, allow_null=True)
    delivery_address = serializers.CharField(required=False, allow_blank=True, max_length=255)
    student_note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class WeekSerializer(serializers.Serializer):
    menu = MenuSerializer(allow_null=True)
    items = WeekItemSerializer(many=True)
    suggested_basket = BasketLineSerializer(many=True)
    my_order = OrderSerializer(allow_null=True)
    budget = BudgetSerializer()
    profile_completed = serializers.BooleanField()


class RatingSerializer(serializers.ModelSerializer):
    dish_id = serializers.PrimaryKeyRelatedField(source="dish", queryset=Dish.objects.all())
    dish_name = serializers.CharField(source="dish.name", read_only=True)

    class Meta:
        model = Rating
        fields = ["id", "dish_id", "dish_name", "stars", "comment", "updated_at"]
        read_only_fields = ["updated_at"]


# --- Provider space ----------------------------------------------------------------------------


class ProviderMenuSerializer(MenuSerializer):
    orders_count = serializers.IntegerField(read_only=True)
    portions_total = serializers.IntegerField(read_only=True)

    class Meta(MenuSerializer.Meta):
        fields = MenuSerializer.Meta.fields + ["orders_count", "portions_total"]


class ProductionDishSerializer(serializers.Serializer):
    dish_id = serializers.IntegerField()
    dish_name = serializers.CharField()
    unit_price = serializers.DecimalField(max_digits=6, decimal_places=2)
    total_portions = serializers.IntegerField()
    by_point_list = serializers.ListField(child=serializers.IntegerField())
    home = serializers.IntegerField()


class ProductionPointSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    address = serializers.CharField()
    orders = serializers.IntegerField()
    portions = serializers.IntegerField()


class DistributionOrderSerializer(serializers.Serializer):
    order_id = serializers.IntegerField()
    student = serializers.CharField()
    phone = serializers.CharField(allow_blank=True)
    address = serializers.CharField(allow_blank=True)
    content = serializers.CharField()
    portions = serializers.IntegerField()


class DistributionGroupSerializer(serializers.Serializer):
    group = serializers.CharField()
    orders = DistributionOrderSerializer(many=True)


class ProductionSerializer(serializers.Serializer):
    menu = MenuSerializer()
    points = ProductionPointSerializer(many=True)
    dishes = ProductionDishSerializer(many=True)
    home_orders = serializers.IntegerField()
    home_portions = serializers.IntegerField()
    orders_count = serializers.IntegerField()
    portions_total = serializers.IntegerField()
    distribution = DistributionGroupSerializer(many=True)
