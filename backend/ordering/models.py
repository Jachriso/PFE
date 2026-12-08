"""Ordering: the weekly cycle of Cabas.

1. The team publishes the menu of the week (WeeklyMenu + MenuItem): the dishes of the caterer's
   catalogue that students can choose this week (all of them by default, at least one vegetarian),
   delivered to the points relais of the menu.
2. Students order before the deadline (Order + OrderLine), one order per student and per week.
   The deadline is 7 days before the first pickup day (ORDER_LEAD_DAYS). They order whole dishes
   of 5 portions (PORTIONS_PER_DISH), 3 at most (MAX_DISHES_PER_WEEK), choose a pickup day for
   each dish (2 or 3 days per menu) and pay when they order (demo payment, see
   services.pay_order_demo). A paid order is not changed: it is cancelled (refunded) until the
   deadline, then placed again. Every dish has the same fixed price for the student
   (PricingSettings.student_meal_price); the price of the dish itself is its preparation cost,
   kept on each order line (OrderLine.unit_cost) to show the gap to the team.
3. After the deadline, the threshold is checked (min_dishes, 4 by default; services.close_menu,
   run by `manage.py close_menus` or services.close_due_menus): reached, the orders go to the
   caterer; not reached, the menu and its orders are cancelled and the payments refunded.
4. The caterer marks each dish "ready" then "handed over" (OrderLine.ready_at / picked_up_at):
   the student follows 4 steps, ordered → confirmed (threshold reached) → ready → picked up.
5. Dishes are picked up at a point relais (Crous residence, maison étudiante, partner school),
   on several days because a dish keeps 3 days; students rate them (Rating) and can report a
   problem (Issue).
"""
from datetime import date, timedelta
from decimal import Decimal

from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q, Sum
from django.utils import timezone
from modelcluster.fields import ParentalKey, ParentalManyToManyField
from modelcluster.models import ClusterableModel
from wagtail.admin.forms import WagtailAdminModelForm
from wagtail.admin.panels import FieldPanel, FieldRowPanel, InlinePanel, MultiFieldPanel
from wagtail.models import Orderable

from catalogue.models import PORTIONS_PER_DISH, Dish, PricingSettings, Provider

MAX_DISHES_PER_WEEK = 3  # a student orders 5, 10 or 15 portions a week (profitability model, B60)
DEFAULT_MIN_DISHES = 4  # below 4 dishes ordered, cooking is not worth it for the caterer (Excel v5)
ORDER_LEAD_DAYS = 7  # orders close 7 days before the first pickup day (time for the caterer to buy and cook)
MAX_PICKUP_DAYS = 3  # a menu has 2 or 3 pickup days

# The 4 steps the student follows, for each dish of an order.
TRACKING_STEPS = ["ordered", "confirmed", "ready", "picked_up"]
TRACKING_LABELS = {
    "ordered": "Commandé",
    "confirmed": "Confirmé",
    "ready": "Prêt",
    "picked_up": "Retiré",
    "cancelled": "Annulé",
}


class LineStatus(models.TextChoices):
    """What the caterer sets on a dish of an order, once the menu is confirmed."""

    CONFIRMED = "confirmed", "Confirmé (à préparer)"
    READY = "ready", "Prêt"
    PICKED_UP = "picked_up", "Remis à l'étudiant"


class DeliveryMode(models.TextChoices):
    PICKUP = "pickup", "Point relais"
    HOME = "home", "Livraison à domicile"


class CollectionPoint(models.Model):
    """A point relais where the caterer drops the dishes and the students pick them up."""

    class Kind(models.TextChoices):
        CROUS = "crous", "Résidence Crous"
        STUDENT_HOUSE = "student_house", "Maison étudiante"
        SCHOOL = "school", "École ou université partenaire"
        OTHER = "other", "Autre"

    name = models.CharField("nom", max_length=120)
    kind = models.CharField("type de lieu", max_length=20, choices=Kind.choices, default=Kind.CROUS)
    address = models.CharField("adresse", max_length=255)
    postal_code = models.CharField("code postal", max_length=10)
    city = models.CharField("ville", max_length=100, default="Paris")
    latitude = models.DecimalField("latitude", max_digits=9, decimal_places=6)
    longitude = models.DecimalField("longitude", max_digits=9, decimal_places=6)
    opening_hours = models.CharField("horaires de retrait", max_length=200, blank=True)
    instructions = models.TextField("consignes de retrait", blank=True)
    has_fridge = models.BooleanField(
        "réfrigérateur sur place", default=False,
        help_text="Sans frigo, les plats doivent être retirés pendant le créneau (chaîne du froid).",
    )
    partner_contact = models.CharField(
        "contact du partenaire", max_length=200, blank=True,
        help_text="Personne qui reçoit les plats sur place (gardien, responsable de la résidence...).",
    )
    is_active = models.BooleanField("actif", default=True)

    panels = [
        FieldRowPanel([FieldPanel("name"), FieldPanel("kind")]),
        FieldPanel("address"),
        FieldRowPanel([FieldPanel("postal_code"), FieldPanel("city")]),
        FieldRowPanel([FieldPanel("latitude"), FieldPanel("longitude")]),
        FieldPanel("opening_hours"),
        FieldPanel("instructions"),
        FieldRowPanel([FieldPanel("has_fridge"), FieldPanel("partner_contact")]),
        FieldPanel("is_active"),
    ]

    class Meta:
        ordering = ["name"]
        verbose_name = "point relais"
        verbose_name_plural = "points relais"

    def __str__(self):
        return self.name

    @property
    def full_address(self):
        return f"{self.address}, {self.postal_code} {self.city}"


class WeeklyMenuForm(WagtailAdminModelForm):
    """Back-office form: a menu is published with points relais and at least one vegetarian dish.

    No dish chosen = all the active dishes of the caterer (added on save, see wagtail_hooks).
    """

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("status") not in (WeeklyMenu.Status.PUBLISHED, WeeklyMenu.Status.SENT):
            return cleaned
        dishes = []
        formset = self.formsets.get("items")
        if formset is not None and formset.is_valid():
            for form in formset.forms:
                data = form.cleaned_data
                if data and not data.get("DELETE") and data.get("dish"):
                    dishes.append(data["dish"])
        if not dishes and cleaned.get("provider"):
            dishes = list(cleaned["provider"].dishes.filter(is_active=True))
        # clean() runs before the instance is filled: give it the dates typed in the form.
        self.instance.order_deadline = cleaned.get("order_deadline") or self.instance.order_deadline
        self.instance.delivery_date = cleaned.get("delivery_date") or self.instance.delivery_date
        self.instance.second_delivery_date = cleaned.get("second_delivery_date")
        self.instance.third_delivery_date = cleaned.get("third_delivery_date")
        problems = self.instance.menu_problems(dishes=dishes, points_count=len(cleaned.get("collection_points") or []))
        if problems:
            raise ValidationError(problems)
        return cleaned


class WeeklyMenu(ClusterableModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Brouillon"
        PUBLISHED = "published", "Publié (commandes ouvertes)"
        SENT = "sent", "Confirmé (envoyé au traiteur)"
        CANCELLED = "cancelled", "Annulé (seuil non atteint)"
        ARCHIVED = "archived", "Archivé"

    provider = models.ForeignKey(
        Provider, on_delete=models.PROTECT, related_name="menus", verbose_name="prestataire"
    )
    title = models.CharField(
        "titre", max_length=120, blank=True, help_text="Facultatif, ex. « Menu d'hiver »."
    )
    week_start = models.DateField("semaine du (lundi)")
    order_deadline = models.DateTimeField(
        "date limite de commande", help_text="7 jours avant le premier jour de retrait (ex. retrait le 14 → limite le 7)."
    )
    delivery_date = models.DateField(
        "jour de retrait 1 : date", help_text="Premier jour de retrait proposé par le traiteur."
    )
    delivery_window = models.CharField("jour de retrait 1 : horaires", max_length=60, default="18h – 20h", blank=True)
    second_delivery_date = models.DateField(
        "jour de retrait 2 : date", null=True, blank=True,
        help_text="Obligatoire pour publier : le traiteur propose 2 ou 3 jours (un plat se garde 3 jours).",
    )
    second_delivery_window = models.CharField(
        "jour de retrait 2 : horaires", max_length=60, default="18h – 20h", blank=True
    )
    third_delivery_date = models.DateField(
        "jour de retrait 3 : date", null=True, blank=True, help_text="Facultatif. Vide = 2 jours de retrait."
    )
    third_delivery_window = models.CharField(
        "jour de retrait 3 : horaires", max_length=60, default="18h – 20h", blank=True
    )
    collection_points = ParentalManyToManyField(
        CollectionPoint, blank=True, related_name="menus", verbose_name="points relais livrés",
        help_text="Où le traiteur dépose les plats cette semaine.",
    )
    min_dishes = models.PositiveSmallIntegerField(
        "seuil (plats minimum)", default=DEFAULT_MIN_DISHES,
        help_text="En dessous, le menu est annulé à la date limite (commande close_menus).",
    )
    home_delivery_enabled = models.BooleanField(
        "livraison à domicile possible", default=False, help_text="Option payante, désactivée pour le lancement."
    )
    home_delivery_fee = models.DecimalField(
        "frais de livraison à domicile (€)", max_digits=6, decimal_places=2, default=Decimal("2.50")
    )
    status = models.CharField("statut", max_length=20, choices=Status.choices, default=Status.DRAFT)
    notes = models.TextField("message aux étudiants", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    panels = [
        MultiFieldPanel(
            [
                FieldPanel("provider"),
                FieldPanel("title"),
                FieldRowPanel([FieldPanel("week_start"), FieldPanel("order_deadline")]),
                FieldRowPanel([FieldPanel("delivery_date"), FieldPanel("delivery_window")]),
                FieldRowPanel([FieldPanel("second_delivery_date"), FieldPanel("second_delivery_window")]),
                FieldRowPanel([FieldPanel("third_delivery_date"), FieldPanel("third_delivery_window")]),
                FieldPanel("collection_points", widget=forms.CheckboxSelectMultiple),
                FieldRowPanel([FieldPanel("min_dishes"), FieldPanel("status")]),
                FieldRowPanel([FieldPanel("home_delivery_enabled"), FieldPanel("home_delivery_fee")]),
                FieldPanel("notes"),
            ],
            heading="La semaine",
        ),
        InlinePanel(
            "items", heading="Plats au choix cette semaine", label="Plat",
            help_text="Laissez vide pour proposer tous les plats actifs du traiteur.",
        ),
    ]

    base_form_class = WeeklyMenuForm

    class Meta:
        ordering = ["-week_start"]
        verbose_name = "menu de la semaine"
        verbose_name_plural = "menus de la semaine"
        constraints = [
            models.UniqueConstraint(fields=["provider", "week_start"], name="one_menu_per_provider_week")
        ]

    def __str__(self):
        label = f"Semaine du {self.week_start:%d/%m/%Y}"
        return f"{label} – {self.title}" if self.title else label

    def menu_problems(self, dishes: list[Dish] | None = None, points_count: int | None = None) -> list[str]:
        """What prevents publishing this menu (empty list = OK)."""
        if dishes is None:
            dishes = [item.dish for item in self.items.all()]
        if points_count is None:
            points_count = self.collection_points.count() if self.pk else 0
        problems = []
        if not dishes:
            problems.append("Le menu ne propose aucun plat.")
        elif not any(d.is_vegetarian for d in dishes):
            problems.append("Proposez au moins un plat végétarien.")
        if points_count == 0:
            problems.append("Choisissez au moins un point relais livré.")
        # Pickup days: 2 or 3, in order. Every rule is skipped while a date is missing (the
        # form already reports the empty required field).
        if self.delivery_date and not self.second_delivery_date:
            problems.append("Proposez 2 ou 3 jours de retrait : renseignez le jour de retrait 2.")
        days = [d for d in (self.delivery_date, self.second_delivery_date, self.third_delivery_date) if d]
        if any(later <= earlier for earlier, later in zip(days, days[1:])):
            problems.append("Les jours de retrait doivent se suivre : jour 1, puis jour 2, puis jour 3.")
        expected = self.expected_deadline_date
        if expected and self.order_deadline and timezone.localdate(self.order_deadline) != expected:
            problems.append(
                f"La date limite de commande doit être {ORDER_LEAD_DAYS} jours avant le premier jour de retrait : "
                f"le {expected:%d/%m/%Y}."
            )
        return problems

    @property
    def expected_deadline_date(self) -> date | None:
        """The day orders must close: ORDER_LEAD_DAYS before the first pickup day."""
        if not self.delivery_date:
            return None
        return self.delivery_date - timedelta(days=ORDER_LEAD_DAYS)

    def fill_with_catalogue(self) -> int:
        """Put all the active dishes of the caterer on the menu, if it has none yet."""
        if self.items.exists():
            return 0
        dishes = self.provider.dishes.filter(is_active=True).order_by("name")
        for position, dish in enumerate(dishes):
            MenuItem.objects.create(menu=self, dish=dish, sort_order=position)
        return len(dishes)

    @property
    def slots(self) -> list[dict]:
        """Pickup days of the menu (2 or 3 once published). The number is the one stored in
        OrderLine.slot: it is the position of the field, never an index in this list."""
        slots = [{"number": 1, "date": self.delivery_date, "window": self.delivery_window}]
        if self.second_delivery_date:
            slots.append({"number": 2, "date": self.second_delivery_date, "window": self.second_delivery_window})
        if self.third_delivery_date:
            slots.append({"number": 3, "date": self.third_delivery_date, "window": self.third_delivery_window})
        return slots

    def slot_date(self, number: int) -> date:
        """Date of a pickup day. Falls back on the last day if the team removed that day
        after orders were placed."""
        dates = {1: self.delivery_date, 2: self.second_delivery_date, 3: self.third_delivery_date}
        return dates.get(number) or self.last_delivery_date

    def slot_window(self, number: int) -> str:
        windows = {1: self.delivery_window, 2: self.second_delivery_window, 3: self.third_delivery_window}
        return windows.get(number) or ""

    @property
    def last_delivery_date(self) -> date:
        return self.third_delivery_date or self.second_delivery_date or self.delivery_date

    def dishes_ordered(self) -> int:
        """Dishes (of 5 portions) ordered this week, all students together."""
        return (
            OrderLine.objects.filter(order__menu=self, order__status=Order.Status.CONFIRMED)
            .aggregate(total=Sum("quantity"))["total"] or 0
        )

    @property
    def is_open(self) -> bool:
        """Can students still order or change their order?"""
        return self.status == self.Status.PUBLISHED and timezone.now() < self.order_deadline

    @classmethod
    def current(cls):
        """The menu shown to students: the next open menu, otherwise the last one published."""
        published = cls.objects.filter(status=cls.Status.PUBLISHED)
        upcoming = published.filter(order_deadline__gt=timezone.now()).order_by("order_deadline")
        return (
            upcoming.first()
            or cls.objects.exclude(status=cls.Status.DRAFT).order_by("-week_start").first()
        )


class MenuItem(Orderable):
    menu = ParentalKey(WeeklyMenu, on_delete=models.CASCADE, related_name="items")
    dish = models.ForeignKey(Dish, on_delete=models.PROTECT, related_name="menu_items", verbose_name="plat")
    price = models.DecimalField(
        "prix de la semaine (€)",
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Vide = prix fixe du barème.",
    )
    max_dishes = models.PositiveIntegerField(
        "plats maximum", null=True, blank=True,
        help_text="Capacité du traiteur, en plats de 5 portions. Vide = illimité.",
    )

    panels = [FieldPanel("dish"), FieldRowPanel([FieldPanel("price"), FieldPanel("max_dishes")])]

    class Meta(Orderable.Meta):
        verbose_name = "plat proposé"
        verbose_name_plural = "plats proposés"
        constraints = [models.UniqueConstraint(fields=["menu", "dish"], name="dish_once_per_menu")]

    def __str__(self):
        return f"{self.dish} ({self.menu})"

    @property
    def unit_price(self) -> Decimal:
        """Price paid by the student for one dish of 5 portions: the fixed price of the price
        scale, unless the team set a price for this week."""
        if self.price is not None:
            return self.price
        if not hasattr(self, "_fixed_price"):
            self._fixed_price = PricingSettings.load().fixed_dish_price()
        return self._fixed_price

    @property
    def unit_cost(self) -> Decimal:
        """Preparation cost of one dish: the base price of the dish (paid to the caterer)."""
        return self.dish.price

    @property
    def price_per_meal(self) -> Decimal:
        return (self.unit_price / PORTIONS_PER_DISH).quantize(Decimal("0.01"))

    def ordered_dishes(self, exclude_order=None) -> int:
        lines = OrderLine.objects.filter(menu_item=self, order__status=Order.Status.CONFIRMED)
        if exclude_order is not None:
            lines = lines.exclude(order=exclude_order)
        return lines.aggregate(total=Sum("quantity"))["total"] or 0

    def remaining_dishes(self, exclude_order=None) -> int | None:
        if self.max_dishes is None:
            return None
        return max(self.max_dishes - self.ordered_dishes(exclude_order), 0)


class Order(ClusterableModel):
    class Status(models.TextChoices):
        # "confirmed" = the order is placed and active. The step "confirmé" shown to the student
        # (threshold reached) comes from the menu: WeeklyMenu.Status.SENT.
        CONFIRMED = "confirmed", "En cours"
        CANCELLED = "cancelled", "Annulée"

    class PaymentStatus(models.TextChoices):
        PENDING = "pending", "À régler"
        PAID = "paid", "Payée"
        REFUNDED = "refunded", "Remboursée"

    class CancelReason(models.TextChoices):
        STUDENT = "student", "Annulée par l'étudiant"
        THRESHOLD = "threshold", "Seuil de plats non atteint"
        TEAM = "team", "Annulée par l'équipe"

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="orders", verbose_name="étudiant"
    )
    menu = models.ForeignKey(
        WeeklyMenu, on_delete=models.PROTECT, related_name="orders", verbose_name="menu"
    )
    status = models.CharField("statut", max_length=20, choices=Status.choices, default=Status.CONFIRMED)
    delivery_mode = models.CharField(
        "mode de remise", max_length=20, choices=DeliveryMode.choices, default=DeliveryMode.PICKUP
    )
    collection_point = models.ForeignKey(
        CollectionPoint,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="orders",
        verbose_name="point relais",
    )
    delivery_address = models.CharField("adresse de livraison", max_length=255, blank=True)
    delivery_fee = models.DecimalField("frais de livraison (€)", max_digits=6, decimal_places=2, default=0)
    total = models.DecimalField("total (€)", max_digits=8, decimal_places=2, default=0)
    payment_status = models.CharField(
        "paiement", max_length=20, choices=PaymentStatus.choices, default=PaymentStatus.PENDING
    )
    payment_reference = models.CharField(
        "référence de paiement", max_length=120, blank=True,
        help_text="Paiement de démonstration : DEMO-… (plus tard, la référence Stripe). Jamais de numéro de carte.",
    )
    paid_at = models.DateTimeField("payée le", null=True, blank=True)
    pickup_code = models.CharField(
        "code de retrait", max_length=8, blank=True,
        help_text="Donné à l'étudiant après le paiement, demandé au point relais.",
    )
    cancel_reason = models.CharField(
        "motif d'annulation", max_length=20, choices=CancelReason.choices, blank=True
    )
    student_note = models.CharField("remarque de l'étudiant", max_length=300, blank=True)
    created_at = models.DateTimeField("créée le", auto_now_add=True)
    updated_at = models.DateTimeField("modifiée le", auto_now=True)

    panels = [
        MultiFieldPanel(
            [
                FieldRowPanel([FieldPanel("student"), FieldPanel("menu")]),
                FieldRowPanel([FieldPanel("status"), FieldPanel("payment_status")]),
                FieldRowPanel([FieldPanel("pickup_code", read_only=True), FieldPanel("payment_reference", read_only=True)]),
                FieldRowPanel([FieldPanel("delivery_mode"), FieldPanel("collection_point")]),
                FieldPanel("delivery_address"),
                FieldPanel("delivery_fee"),
                FieldPanel("student_note"),
            ],
            heading="Commande",
        ),
        InlinePanel("lines", heading="Plats commandés", label="Plat"),
    ]

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "commande"
        verbose_name_plural = "commandes"
        constraints = [
            models.UniqueConstraint(
                fields=["student", "menu"],
                condition=Q(status="confirmed"),
                name="one_confirmed_order_per_student_and_week",
            ),
            # Orders created by hand in the back-office have no code: only real codes are unique.
            models.UniqueConstraint(
                fields=["menu", "pickup_code"],
                condition=Q(pickup_code__gt=""),
                name="unique_pickup_code_per_menu",
            ),
        ]

    def __str__(self):
        return f"Commande n°{self.pk} – {self.student}"

    @property
    def dishes(self) -> int:
        return sum(line.quantity for line in self.lines.all())

    @property
    def portions(self) -> int:
        return self.dishes * PORTIONS_PER_DISH

    # Columns of the back-office list (Commandes) and of its CSV / Excel / PDF exports.

    def week(self) -> str:
        return f"{self.menu.week_start:%d/%m/%Y}"

    week.short_description = "semaine du"

    def caterer(self) -> str:
        return self.menu.provider.name

    caterer.short_description = "traiteur"

    def pickup_days(self) -> str:
        """Pickup day(s) of the dishes, e.g. « ven. 18/12, mar. 22/12 »."""
        days = sorted({self.menu.slot_date(line.slot) for line in self.lines.all()})
        names = ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."]
        return ", ".join(f"{names[d.weekday()]} {d:%d/%m}" for d in days)

    pickup_days.short_description = "retrait"

    def content(self) -> str:
        return ", ".join(f"{line.quantity} × {line.dish_name}" for line in self.lines.all())

    content.short_description = "plats"

    def paid(self) -> Decimal:
        return self.dishes_price

    paid.short_description = "payé (€)"

    def cost(self) -> Decimal:
        return self.preparation_cost

    cost.short_description = "coût préparation (€)"

    def gap(self) -> Decimal:
        return self.price_gap

    gap.short_description = "écart (€)"

    @property
    def dishes_price(self) -> Decimal:
        """What the student pays for the dishes (delivery fee excluded)."""
        return sum((line.line_total for line in self.lines.all()), Decimal("0"))

    @property
    def preparation_cost(self) -> Decimal:
        """What the dishes cost to prepare (base price of each dish, kept at order time)."""
        return sum((line.line_cost for line in self.lines.all()), Decimal("0"))

    @property
    def price_gap(self) -> Decimal:
        """Paid by the student − preparation cost. Positive: margin of Cabas; negative: aid paid by Cabas."""
        return self.dishes_price - self.preparation_cost

    def recompute_total(self, save: bool = True) -> Decimal:
        lines_total = sum((line.unit_price * line.quantity for line in self.lines.all()), Decimal("0"))
        self.total = (lines_total + (self.delivery_fee or 0)).quantize(Decimal("0.01"))
        if save:
            self.save(update_fields=["total", "updated_at"])
        return self.total

    @property
    def is_paid(self) -> bool:
        return self.payment_status == self.PaymentStatus.PAID

    @property
    def cancelled_for_threshold(self) -> bool:
        """Cancelled because the menu did not reach its threshold (and not by the student)."""
        if self.status != self.Status.CANCELLED:
            return False
        if self.cancel_reason:
            return self.cancel_reason == self.CancelReason.THRESHOLD
        return self.menu.status == WeeklyMenu.Status.CANCELLED  # orders cancelled before the reason existed

    @property
    def step(self) -> int:
        """Where the order stands, from 1 (ordered) to 4 (picked up): its least advanced dish.
        0 for a cancelled order."""
        if self.status == self.Status.CANCELLED:
            return 0
        steps = [line.step_in(self.menu) for line in self.lines.all()]
        if steps:
            return min(steps)
        return 2 if self.menu.status in (WeeklyMenu.Status.SENT, WeeklyMenu.Status.ARCHIVED) else 1

    def tracking(self) -> tuple[str, str]:
        """Status shown to the student (code, label): ordered → confirmed → ready → picked_up,
        or cancelled with its reason."""
        if self.status == self.Status.CANCELLED:
            refund = " Paiement remboursé." if self.payment_status == self.PaymentStatus.REFUNDED else ""
            if self.cancelled_for_threshold:
                return (
                    "cancelled",
                    f"Annulée : moins de {self.menu.min_dishes} plats commandés cette semaine, "
                    f"le traiteur ne cuisine pas.{refund}",
                )
            return "cancelled", f"Annulée.{refund}"
        code = TRACKING_STEPS[self.step - 1]
        return code, TRACKING_LABELS[code]

    @property
    def is_delivered(self) -> bool:
        """At least one dish received: the student can rate."""
        if self.status != self.Status.CONFIRMED:
            return False
        today = timezone.localdate()
        return any(line.is_received(self.menu, today) for line in self.lines.all())


class OrderLine(models.Model):
    order = ParentalKey(Order, on_delete=models.CASCADE, related_name="lines")
    menu_item = models.ForeignKey(
        MenuItem, on_delete=models.PROTECT, related_name="order_lines", verbose_name="plat de la semaine"
    )
    # Snapshot at order time, so that a later price change does not modify past orders.
    dish = models.ForeignKey(Dish, on_delete=models.PROTECT, related_name="order_lines", editable=False)
    dish_name = models.CharField(max_length=120, editable=False)
    unit_price = models.DecimalField(max_digits=6, decimal_places=2, editable=False)
    unit_cost = models.DecimalField(
        "coût de préparation d'un plat (€)", max_digits=6, decimal_places=2, null=True, editable=False
    )
    quantity = models.PositiveSmallIntegerField(
        "plats (de 5 portions)", validators=[MinValueValidator(1), MaxValueValidator(MAX_DISHES_PER_WEEK)]
    )
    slot = models.PositiveSmallIntegerField(
        "jour de retrait", choices=[(1, "Jour 1"), (2, "Jour 2"), (3, "Jour 3")], default=1
    )
    # Set by the caterer once the menu is confirmed (services.set_line_status). The team can
    # correct them here if the caterer clicked by mistake.
    ready_at = models.DateTimeField("prêt le", null=True, blank=True)
    picked_up_at = models.DateTimeField("remis le", null=True, blank=True)

    panels = [
        FieldRowPanel([FieldPanel("menu_item"), FieldPanel("quantity"), FieldPanel("slot")]),
        FieldRowPanel([FieldPanel("ready_at"), FieldPanel("picked_up_at")]),
    ]

    class Meta:
        verbose_name = "plat commandé"
        verbose_name_plural = "plats commandés"

    def __str__(self):
        return f"{self.quantity} plat(s) × {self.dish_name}"

    @property
    def portions(self) -> int:
        return self.quantity * PORTIONS_PER_DISH

    # The methods below take the menu as argument: callers already have it (order.menu), and
    # reading self.order.menu here would cost one query per line.

    def step_in(self, menu: WeeklyMenu) -> int:
        """Step of this dish, from 1 to 4: ordered, confirmed (threshold reached), ready, picked up."""
        if self.picked_up_at or menu.status == WeeklyMenu.Status.ARCHIVED:
            return 4
        if self.ready_at:
            return 3
        if menu.status == WeeklyMenu.Status.SENT:
            return 2
        return 1

    def is_received(self, menu: WeeklyMenu, today: date | None = None) -> bool:
        """Handed over, or its pickup day has come: the dish can be rated."""
        if self.picked_up_at:
            return True
        return menu.slot_date(self.slot) <= (today or timezone.localdate())

    def save(self, *args, **kwargs):
        if self.menu_item_id and (not self.dish_id or self.dish_id != self.menu_item.dish_id):
            self.dish = self.menu_item.dish
            self.dish_name = self.menu_item.dish.name
            self.unit_price = self.menu_item.unit_price
            self.unit_cost = self.menu_item.unit_cost
        if self.unit_price is None:
            self.unit_price = self.menu_item.unit_price
        if self.unit_cost is None:
            self.unit_cost = self.menu_item.unit_cost
        if not self.dish_name:
            self.dish_name = self.menu_item.dish.name
        super().save(*args, **kwargs)

    @property
    def line_total(self) -> Decimal:
        return self.unit_price * self.quantity

    @property
    def line_cost(self) -> Decimal:
        return (self.unit_cost if self.unit_cost is not None else self.unit_price) * self.quantity


class Rating(models.Model):
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ratings", verbose_name="étudiant"
    )
    dish = models.ForeignKey(Dish, on_delete=models.CASCADE, related_name="ratings", verbose_name="plat")
    stars = models.PositiveSmallIntegerField(
        "note", validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comment = models.CharField("commentaire", max_length=500, blank=True)
    created_at = models.DateTimeField("créée le", auto_now_add=True)
    updated_at = models.DateTimeField("modifiée le", auto_now=True)

    panels = [FieldPanel("student"), FieldPanel("dish"), FieldPanel("stars"), FieldPanel("comment")]

    class Meta:
        ordering = ["-updated_at"]
        verbose_name = "note"
        verbose_name_plural = "notes"
        constraints = [models.UniqueConstraint(fields=["student", "dish"], name="one_rating_per_dish")]

    def __str__(self):
        return f"{self.dish} : {self.stars}/5"


class Issue(models.Model):
    """« Signaler un problème » on an order (decision 16 of the team synthesis)."""

    class Category(models.TextChoices):
        MISSING = "missing", "Plat manquant ou erroné"
        QUALITY = "quality", "Qualité, goût, quantité"
        DELIVERY = "delivery", "Retard ou problème de retrait"
        ALLERGEN = "allergen", "Allergène ou étiquetage"
        OTHER = "other", "Autre"

    class Status(models.TextChoices):
        OPEN = "open", "À traiter"
        RESOLVED = "resolved", "Résolu"

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="issues", verbose_name="commande")
    category = models.CharField("type", max_length=20, choices=Category.choices)
    message = models.TextField("message")
    status = models.CharField("statut", max_length=20, choices=Status.choices, default=Status.OPEN)
    admin_response = models.TextField("réponse de l'équipe", blank=True)
    created_at = models.DateTimeField("signalé le", auto_now_add=True)

    panels = [
        FieldPanel("order", read_only=True),
        FieldPanel("category"),
        FieldPanel("message"),
        FieldPanel("status"),
        FieldPanel("admin_response"),
    ]

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "signalement"
        verbose_name_plural = "signalements"

    def __str__(self):
        return f"{self.get_category_display()} – commande n°{self.order_id}"
