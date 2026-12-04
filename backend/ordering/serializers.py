from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from accounts.serializers import AllergenSerializer, CollectionPointSerializer, TagSerializer
from catalogue.models import PORTIONS_PER_DISH, Dish

from .models import MAX_DISHES_PER_WEEK, DeliveryMode, Issue, Order, OrderLine, Rating, WeeklyMenu


class PriceBreakdownSerializer(serializers.Serializer):
    """Cost of one portion, computed from the recipe and the price scale."""

    ingredients = serializers.DecimalField(max_digits=6, decimal_places=2, allow_null=True)
    labour = serializers.DecimalField(max_digits=6, decimal_places=2, allow_null=True)
    box = serializers.DecimalField(max_digits=6, decimal_places=2, allow_null=True)
    charges = serializers.DecimalField(max_digits=6, decimal_places=2, allow_null=True)
    computed_price = serializers.DecimalField(max_digits=6, decimal_places=2, allow_null=True)


class DishSerializer(serializers.ModelSerializer):
    allergens = AllergenSerializer(many=True, read_only=True)
    price_per_meal = serializers.DecimalField(max_digits=6, decimal_places=2, read_only=True)
    price_breakdown = serializers.SerializerMethodField()
    tags = TagSerializer(many=True, read_only=True)
    image_url = serializers.SerializerMethodField()
    provider_name = serializers.CharField(source="provider.name", read_only=True)

    class Meta:
        model = Dish
        fields = [
            "id", "name", "description", "image_url", "provider_name", "price", "price_per_meal",
            "price_breakdown", "portion_grams",
            "calories_kcal", "proteins_g", "ingredients", "is_vegetarian", "is_vegan",
            "contains_pork", "is_halal", "allergens", "tags", "shelf_life_days", "reheating",
        ]

    @extend_schema_field(PriceBreakdownSerializer(allow_null=True))
    def get_price_breakdown(self, dish):
        if dish.computed_price is None:
            return None
        return {
            "ingredients": dish.cost_ingredients, "labour": dish.cost_labour, "box": dish.cost_box,
            "charges": dish.cost_charges, "computed_price": dish.computed_price,
        }

    def get_image_url(self, dish) -> str | None:
        if not dish.image:
            return None
        url = dish.image.get_rendition("fill-720x480|jpegquality-80").url
        request = self.context.get("request")
        return request.build_absolute_uri(url) if request else url


class SlotSerializer(serializers.Serializer):
    number = serializers.IntegerField()
    date = serializers.DateField()
    window = serializers.CharField(allow_blank=True)


class MenuSerializer(serializers.ModelSerializer):
    label = serializers.CharField(source="__str__", read_only=True)
    provider_name = serializers.CharField(source="provider.name", read_only=True)
    is_open = serializers.BooleanField(read_only=True)
    slots = SlotSerializer(many=True, read_only=True)
    collection_point_ids = serializers.PrimaryKeyRelatedField(
        source="collection_points", many=True, read_only=True, help_text="Points relais livrés cette semaine."
    )
    dishes_ordered = serializers.SerializerMethodField(help_text="Plats commandés par tous les étudiants.")

    class Meta:
        model = WeeklyMenu
        fields = [
            "id", "label", "title", "provider_name", "week_start", "order_deadline", "delivery_date",
            "delivery_window", "second_delivery_date", "second_delivery_window", "slots", "collection_point_ids",
            "min_dishes", "dishes_ordered", "home_delivery_enabled", "home_delivery_fee", "status", "is_open", "notes",
        ]

    def get_dishes_ordered(self, menu) -> int:
        return menu.dishes_ordered()


class WeekItemSerializer(serializers.Serializer):
    menu_item_id = serializers.IntegerField(source="menu_item.id")
    unit_price = serializers.DecimalField(
        source="menu_item.unit_price", max_digits=6, decimal_places=2, help_text="Prix du plat de 5 portions."
    )
    price_per_meal = serializers.DecimalField(source="menu_item.price_per_meal", max_digits=6, decimal_places=2)
    dish = DishSerializer(source="menu_item.dish")
    rank = serializers.IntegerField()
    score = serializers.FloatField()
    match = serializers.FloatField(help_text="Proximité avec les goûts de l'étudiant (cosinus).")
    popularity = serializers.FloatField(help_text="Popularité du plat, entre 0 et 1.")
    compatible = serializers.BooleanField(help_text="Faux si le régime ou une allergie exclut le plat.")
    remaining = serializers.IntegerField(allow_null=True, help_text="Plats restants, null = illimité.")
    reasons = serializers.ListField(child=serializers.CharField())
    warnings = serializers.ListField(child=serializers.CharField())
    my_rating = serializers.IntegerField(allow_null=True)
    avg_rating = serializers.FloatField(allow_null=True)
    ratings_count = serializers.IntegerField()


class BasketLineSerializer(serializers.Serializer):
    menu_item_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1, max_value=MAX_DISHES_PER_WEEK, help_text="Plats de 5 portions.")
    slot = serializers.IntegerField(min_value=1, max_value=2, default=1, help_text="Créneau de retrait (1 ou 2).")


class BudgetSerializer(serializers.Serializer):
    weekly_budget = serializers.DecimalField(max_digits=6, decimal_places=2)
    dishes_per_week = serializers.IntegerField()
    meals_per_week = serializers.IntegerField()
    budget_per_meal = serializers.DecimalField(max_digits=6, decimal_places=2)


class OrderLineSerializer(serializers.ModelSerializer):
    menu_item_id = serializers.IntegerField(read_only=True)
    dish_id = serializers.IntegerField(read_only=True)
    line_total = serializers.DecimalField(max_digits=8, decimal_places=2, read_only=True)
    portions = serializers.IntegerField(read_only=True)

    class Meta:
        model = OrderLine
        fields = ["id", "menu_item_id", "dish_id", "dish_name", "unit_price", "quantity", "slot", "portions", "line_total"]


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
    dishes = serializers.IntegerField(read_only=True)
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
            "delivery_address", "delivery_fee", "total", "dishes", "portions", "payment_status", "payment_status_label",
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
    dishes_total = serializers.IntegerField(read_only=True)
    portions_total = serializers.SerializerMethodField()

    class Meta(MenuSerializer.Meta):
        fields = MenuSerializer.Meta.fields + ["orders_count", "dishes_total", "portions_total"]

    def get_portions_total(self, menu) -> int:
        return (menu.dishes_total or 0) * PORTIONS_PER_DISH


class ProductionDishSerializer(serializers.Serializer):
    dish_id = serializers.IntegerField()
    dish_name = serializers.CharField()
    unit_price = serializers.DecimalField(max_digits=6, decimal_places=2)
    total_dishes = serializers.IntegerField()
    total_portions = serializers.IntegerField()
    slot_1 = serializers.IntegerField(help_text="Plats à livrer au créneau 1.")
    slot_2 = serializers.IntegerField(help_text="Plats à livrer au créneau 2.")
    by_point_list = serializers.ListField(child=serializers.IntegerField())
    home = serializers.IntegerField()


class ProductionPointSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    address = serializers.CharField()
    orders = serializers.IntegerField()
    dishes = serializers.IntegerField()
    portions = serializers.IntegerField()


class DistributionOrderSerializer(serializers.Serializer):
    order_id = serializers.IntegerField()
    student = serializers.CharField()
    phone = serializers.CharField(allow_blank=True)
    address = serializers.CharField(allow_blank=True)
    content = serializers.CharField()
    dishes = serializers.IntegerField()
    portions = serializers.IntegerField()


class DistributionGroupSerializer(serializers.Serializer):
    group = serializers.CharField()
    orders = DistributionOrderSerializer(many=True)


class ProductionSerializer(serializers.Serializer):
    menu = MenuSerializer()
    points = ProductionPointSerializer(many=True)
    dishes = ProductionDishSerializer(many=True)
    home_orders = serializers.IntegerField()
    home_dishes = serializers.IntegerField()
    home_portions = serializers.IntegerField()
    orders_count = serializers.IntegerField()
    dishes_total = serializers.IntegerField()
    portions_total = serializers.IntegerField()
    min_dishes = serializers.IntegerField()
    threshold_reached = serializers.BooleanField()
    distribution = DistributionGroupSerializer(many=True)
