from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from accounts.serializers import AllergenSerializer, CollectionPointSerializer, TagSerializer
from catalogue.models import PORTIONS_PER_DISH, Dish

from .models import (
    MAX_DISHES_PER_WEEK,
    MAX_PICKUP_DAYS,
    TRACKING_LABELS,
    TRACKING_STEPS,
    DeliveryMode,
    Issue,
    LineStatus,
    Order,
    OrderLine,
    Rating,
    WeeklyMenu,
)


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
            "delivery_window", "second_delivery_date", "second_delivery_window", "third_delivery_date",
            "third_delivery_window", "slots", "collection_point_ids",
            "min_dishes", "dishes_ordered", "home_delivery_enabled", "home_delivery_fee", "status", "is_open", "notes",
        ]

    def get_dishes_ordered(self, menu) -> int:
        return menu.dishes_ordered()


class WeekItemSerializer(serializers.Serializer):
    menu_item_id = serializers.IntegerField(source="menu_item.id")
    unit_price = serializers.DecimalField(
        source="menu_item.unit_price", max_digits=6, decimal_places=2,
        help_text="Prix fixe du plat de 5 portions, le même pour tous les plats.",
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
    slot = serializers.IntegerField(
        min_value=1, max_value=MAX_PICKUP_DAYS, default=1, help_text="Jour de retrait du plat (1, 2 ou 3, voir menu.slots)."
    )


class BudgetSerializer(serializers.Serializer):
    weekly_budget = serializers.DecimalField(max_digits=6, decimal_places=2)
    dishes_per_week = serializers.IntegerField()
    meals_per_week = serializers.IntegerField()
    budget_per_meal = serializers.DecimalField(max_digits=6, decimal_places=2)
    monthly_budget = serializers.DecimalField(
        max_digits=7, decimal_places=2, help_text="Plafond du mois pour l'étudiant (200 €)."
    )
    month_spent = serializers.DecimalField(
        max_digits=8, decimal_places=2, help_text="Déjà payé pour les plats retirés ce mois-là (commandes annulées exclues)."
    )
    month = serializers.DateField(help_text="Premier jour du mois concerné : celui du premier retrait du menu affiché.")


class TrackingSerializer(serializers.Serializer):
    """The 4 steps followed by the student: ordered, confirmed (threshold reached), ready, picked up."""

    code = serializers.ChoiceField(choices=[*TRACKING_STEPS, "cancelled"])
    label = serializers.CharField()
    step = serializers.IntegerField(help_text="De 1 (commandé) à 4 (retiré), 0 si la commande est annulée.")


def tracking_of_step(step: int) -> dict:
    code = TRACKING_STEPS[step - 1]
    return {"code": code, "label": TRACKING_LABELS[code], "step": step}


class OrderLineSerializer(serializers.ModelSerializer):
    """One dish of an order (or 2 if the same recipe is taken twice for the same day).

    Needs context["menu"] (the menu of the order) and context["cancelled"] (order cancelled).
    """

    menu_item_id = serializers.IntegerField(read_only=True)
    dish_id = serializers.IntegerField(read_only=True)
    line_total = serializers.DecimalField(max_digits=8, decimal_places=2, read_only=True)
    portions = serializers.IntegerField(read_only=True)
    pickup_date = serializers.SerializerMethodField(help_text="Jour de retrait choisi pour ce plat.")
    pickup_window = serializers.SerializerMethodField()
    tracking = serializers.SerializerMethodField()
    can_rate = serializers.SerializerMethodField()

    class Meta:
        model = OrderLine
        fields = [
            "id", "menu_item_id", "dish_id", "dish_name", "unit_price", "quantity", "slot", "portions", "line_total",
            "pickup_date", "pickup_window", "ready_at", "picked_up_at", "tracking", "can_rate",
        ]

    @extend_schema_field(serializers.DateField())
    def get_pickup_date(self, line):
        return self.context["menu"].slot_date(line.slot)

    def get_pickup_window(self, line) -> str:
        return self.context["menu"].slot_window(line.slot)

    @extend_schema_field(TrackingSerializer)
    def get_tracking(self, line):
        if self.context.get("cancelled"):
            return {"code": "cancelled", "label": TRACKING_LABELS["cancelled"], "step": 0}
        return tracking_of_step(line.step_in(self.context["menu"]))

    def get_can_rate(self, line) -> bool:
        return not self.context.get("cancelled") and line.is_received(self.context["menu"])


class IssueSerializer(serializers.ModelSerializer):
    category_label = serializers.CharField(source="get_category_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Issue
        fields = ["id", "category", "category_label", "message", "status", "status_label", "admin_response", "created_at"]
        read_only_fields = ["status", "admin_response", "created_at"]


class OrderSerializer(serializers.ModelSerializer):
    menu = MenuSerializer(read_only=True)
    lines = serializers.SerializerMethodField()
    issues = IssueSerializer(many=True, read_only=True)
    collection_point = CollectionPointSerializer(read_only=True)
    dishes = serializers.IntegerField(read_only=True)
    portions = serializers.IntegerField(read_only=True)
    payment_status_label = serializers.CharField(source="get_payment_status_display", read_only=True)
    delivery_mode_label = serializers.CharField(source="get_delivery_mode_display", read_only=True)
    pickup_code = serializers.SerializerMethodField(
        help_text="Code à présenter au point relais. Vide tant que la commande n'est pas payée, ou si elle est annulée."
    )
    tracking = serializers.SerializerMethodField()
    can_edit = serializers.SerializerMethodField(help_text="Vrai tant que la commande n'est pas payée et que le menu est ouvert.")
    can_cancel = serializers.SerializerMethodField(help_text="Vrai jusqu'à la date limite : une commande payée est alors remboursée.")
    can_rate = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            "id", "menu", "status", "tracking", "delivery_mode", "delivery_mode_label", "collection_point",
            "delivery_address", "delivery_fee", "total", "dishes", "portions", "payment_status", "payment_status_label",
            "paid_at", "pickup_code", "student_note", "lines", "issues", "can_edit", "can_cancel", "can_rate",
            "created_at", "updated_at",
        ]

    @extend_schema_field(OrderLineSerializer(many=True))
    def get_lines(self, order):
        context = {**self.context, "menu": order.menu, "cancelled": order.status == Order.Status.CANCELLED}
        return OrderLineSerializer(order.lines.all(), many=True, context=context).data

    def get_pickup_code(self, order) -> str:
        return order.pickup_code if order.status == Order.Status.CONFIRMED and order.is_paid else ""

    @extend_schema_field(TrackingSerializer)
    def get_tracking(self, order):
        code, label = order.tracking()
        return {"code": code, "label": label, "step": order.step}

    def get_can_edit(self, order) -> bool:
        return order.status == Order.Status.CONFIRMED and order.menu.is_open and not order.is_paid

    def get_can_cancel(self, order) -> bool:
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
    unit_price = serializers.DecimalField(
        max_digits=6, decimal_places=2, help_text="Prix payé au traiteur pour un plat de 5 portions."
    )
    total_dishes = serializers.IntegerField()
    total_portions = serializers.IntegerField()
    slot_1 = serializers.IntegerField(help_text="Plats à livrer au créneau 1.")
    slot_2 = serializers.IntegerField(help_text="Plats à livrer au créneau 2.")
    slot_3 = serializers.IntegerField(help_text="Plats à livrer au créneau 3 (0 si le menu n'a que 2 jours).")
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
    pickup_code = serializers.CharField(allow_blank=True)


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
    min_dishes = serializers.IntegerField(help_text="0 = pas de seuil.")
    has_threshold = serializers.BooleanField()
    threshold_reached = serializers.BooleanField()
    cost_total = serializers.DecimalField(
        max_digits=10, decimal_places=2, help_text="Montant dû au traiteur pour les plats de la semaine."
    )
    distribution = DistributionGroupSerializer(many=True)


# The orders received by the caterer: pickup day → point relais → dishes and handover list.


class ScheduleLineSerializer(serializers.Serializer):
    line_id = serializers.IntegerField()
    dish_id = serializers.IntegerField()
    dish_name = serializers.CharField()
    quantity = serializers.IntegerField(help_text="Plats de 5 portions.")
    step = serializers.IntegerField(help_text="1 commandé, 2 confirmé (à préparer), 3 prêt, 4 remis.")
    ready_at = serializers.DateTimeField(allow_null=True)
    picked_up_at = serializers.DateTimeField(allow_null=True)


class ScheduleOrderSerializer(serializers.Serializer):
    order_id = serializers.IntegerField()
    student = serializers.CharField()
    phone = serializers.CharField(allow_blank=True)
    address = serializers.CharField(allow_blank=True)
    pickup_code = serializers.CharField(allow_blank=True, help_text="Code présenté par l'étudiant au retrait.")
    payment_status = serializers.CharField()
    lines = ScheduleLineSerializer(many=True)


class ScheduleDishSerializer(serializers.Serializer):
    dish_id = serializers.IntegerField()
    dish_name = serializers.CharField()
    quantity = serializers.IntegerField(help_text="Plats à préparer pour ce jour et ce point relais.")
    ready = serializers.IntegerField()
    picked_up = serializers.IntegerField()


class SchedulePointSerializer(serializers.Serializer):
    point_id = serializers.IntegerField(allow_null=True, help_text="null = livraison à domicile.")
    name = serializers.CharField()
    address = serializers.CharField(allow_blank=True)
    dishes = ScheduleDishSerializer(many=True)
    orders = ScheduleOrderSerializer(many=True)


class ScheduleDaySerializer(serializers.Serializer):
    slot = serializers.IntegerField()
    date = serializers.DateField()
    window = serializers.CharField(allow_blank=True)
    dishes_total = serializers.IntegerField()
    ready_total = serializers.IntegerField()
    picked_up_total = serializers.IntegerField()
    points = SchedulePointSerializer(many=True)


class ScheduleSerializer(serializers.Serializer):
    menu = MenuSerializer()
    can_update = serializers.BooleanField(help_text="Vrai quand le menu est confirmé : le traiteur peut marquer prêt / remis.")
    orders_count = serializers.IntegerField()
    dishes_total = serializers.IntegerField()
    days = ScheduleDaySerializer(many=True)


class MarkReadySerializer(serializers.Serializer):
    dish_id = serializers.IntegerField()
    slot = serializers.IntegerField(min_value=1, max_value=MAX_PICKUP_DAYS, help_text="Jour de retrait.")
    collection_point_id = serializers.IntegerField(
        required=False, allow_null=True, help_text="Un seul point relais. Absent = tous les points de ce jour."
    )


class LineStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=LineStatus.choices)


# --- Team --------------------------------------------------------------------------------------


class AdminSummarySerializer(serializers.Serializer):
    """Key figures of the week for the administrator's home page in the app."""

    menu = MenuSerializer(allow_null=True)
    orders_count = serializers.IntegerField()
    dishes_ordered = serializers.IntegerField()
    min_dishes = serializers.IntegerField(help_text="0 = pas de seuil.")
    revenue_total = serializers.DecimalField(max_digits=10, decimal_places=2, help_text="Payé par les étudiants.")
    cost_total = serializers.DecimalField(max_digits=10, decimal_places=2, help_text="Payé au traiteur.")
    margin_total = serializers.DecimalField(
        max_digits=10, decimal_places=2, help_text="Différence pour Cabas (négative = à la charge de Cabas)."
    )
    students_count = serializers.IntegerField()
    open_issues_count = serializers.IntegerField()
    menus_to_publish = serializers.IntegerField(help_text="Menus encore en brouillon.")
