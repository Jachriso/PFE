"""Ordering: the weekly cycle of Cabas.

1. The team publishes the menu of the week (WeeklyMenu + MenuItem): the dishes of the caterer's
   catalogue that students can choose this week (all of them by default, at least one vegetarian),
   delivered to the points relais of the menu.
2. Students order before the deadline (Order + OrderLine), one order per student and per week,
   which they can change or cancel until the deadline. They order whole dishes of 5 portions
   (PORTIONS_PER_DISH), 2 at most (MAX_DISHES_PER_WEEK), and choose a pickup slot for each dish.
3. After the deadline, `manage.py close_menus` checks the threshold (min_dishes, 4 by default):
   reached, the orders go to the caterer (services.production_summary); not reached, the menu
   and its orders are cancelled.
4. Dishes are delivered to a point relais (Crous residence, maison étudiante, partner school),
   twice a week because a dish keeps 3 days; students rate them (Rating) and can report a problem (Issue).
"""
from datetime import date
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

from catalogue.models import PORTIONS_PER_DISH, Dish, Provider

MAX_DISHES_PER_WEEK = 2  # a student orders at most 2 dishes (10 portions) a week
DEFAULT_MIN_DISHES = 4  # below 4 dishes ordered, cooking is not worth it for the caterer (Excel v5)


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
        self.instance.delivery_date = cleaned.get("delivery_date") or self.instance.delivery_date
        self.instance.second_delivery_date = cleaned.get("second_delivery_date")
        problems = self.instance.menu_problems(dishes=dishes, points_count=len(cleaned.get("collection_points") or []))
        if problems:
            raise ValidationError(problems)
        return cleaned


class WeeklyMenu(ClusterableModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Brouillon"
        PUBLISHED = "published", "Publié (commandes ouvertes)"
        SENT = "sent", "Envoyé au prestataire"
        CANCELLED = "cancelled", "Annulé (seuil non atteint)"
        ARCHIVED = "archived", "Archivé"

    provider = models.ForeignKey(
        Provider, on_delete=models.PROTECT, related_name="menus", verbose_name="prestataire"
    )
    title = models.CharField(
        "titre", max_length=120, blank=True, help_text="Facultatif, ex. « Menu d'hiver »."
    )
    week_start = models.DateField("semaine du (lundi)")
    order_deadline = models.DateTimeField("date limite de commande")
    delivery_date = models.DateField(
        "créneau 1 : date de retrait", help_text="Un plat se garde 3 jours : premier retrait en début de semaine."
    )
    delivery_window = models.CharField("créneau 1 : horaires", max_length=60, default="18h – 20h", blank=True)
    second_delivery_date = models.DateField(
        "créneau 2 : date de retrait", null=True, blank=True,
        help_text="Deuxième retrait 3 jours plus tard, pour le 2ᵉ plat. Vide = un seul créneau.",
    )
    second_delivery_window = models.CharField(
        "créneau 2 : horaires", max_length=60, default="18h – 20h", blank=True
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
        if self.second_delivery_date and self.second_delivery_date <= self.delivery_date:
            problems.append("Le créneau 2 doit être après le créneau 1.")
        return problems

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
        """Pickup slots of the week: 1, or 2 when a second date is set."""
        slots = [{"number": 1, "date": self.delivery_date, "window": self.delivery_window}]
        if self.second_delivery_date:
            slots.append({"number": 2, "date": self.second_delivery_date, "window": self.second_delivery_window})
        return slots

    @property
    def last_delivery_date(self) -> date:
        return self.second_delivery_date or self.delivery_date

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
        help_text="Laisser vide pour utiliser le prix du plat.",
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
        """Price of one dish of 5 portions."""
        return self.price if self.price is not None else self.dish.price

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
        CONFIRMED = "confirmed", "Confirmée"
        CANCELLED = "cancelled", "Annulée"

    class PaymentStatus(models.TextChoices):
        PENDING = "pending", "À régler"
        PAID = "paid", "Payée"
        REFUNDED = "refunded", "Remboursée"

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
        "référence de paiement", max_length=120, blank=True, help_text="Réservé au paiement en ligne (Stripe)."
    )
    student_note = models.CharField("remarque de l'étudiant", max_length=300, blank=True)
    created_at = models.DateTimeField("créée le", auto_now_add=True)
    updated_at = models.DateTimeField("modifiée le", auto_now=True)

    panels = [
        MultiFieldPanel(
            [
                FieldRowPanel([FieldPanel("student"), FieldPanel("menu")]),
                FieldRowPanel([FieldPanel("status"), FieldPanel("payment_status")]),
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
            )
        ]

    def __str__(self):
        return f"Commande n°{self.pk} – {self.student}"

    @property
    def dishes(self) -> int:
        return sum(line.quantity for line in self.lines.all())

    @property
    def portions(self) -> int:
        return self.dishes * PORTIONS_PER_DISH

    def recompute_total(self, save: bool = True) -> Decimal:
        lines_total = sum((line.unit_price * line.quantity for line in self.lines.all()), Decimal("0"))
        self.total = (lines_total + (self.delivery_fee or 0)).quantize(Decimal("0.01"))
        if save:
            self.save(update_fields=["total", "updated_at"])
        return self.total

    def tracking(self, today: date | None = None) -> tuple[str, str]:
        """Status shown to the student, derived from the menu dates (code, label)."""
        if self.status == self.Status.CANCELLED:
            if self.menu.status == WeeklyMenu.Status.CANCELLED:
                return "cancelled", f"Annulée : moins de {self.menu.min_dishes} plats commandés cette semaine"
            return "cancelled", "Annulée"
        if self.menu.is_open:
            return "editable", "Confirmée, modifiable"
        today = today or timezone.localdate()
        dates = sorted({self.menu.delivery_date if line.slot == 1 else self.menu.last_delivery_date
                        for line in self.lines.all()}) or [self.menu.delivery_date]
        if today < dates[0]:
            return "preparing", "En préparation"
        if today in dates:
            if self.delivery_mode == DeliveryMode.HOME:
                return "today", "Livraison aujourd'hui"
            return "today", "À récupérer aujourd'hui"
        if today < dates[-1]:
            return "preparing", "1er plat récupéré, 2ᵉ plat en préparation"
        return "delivered", "Livrée"

    @property
    def is_delivered(self) -> bool:
        return self.status == self.Status.CONFIRMED and timezone.localdate() >= self.menu.delivery_date


class OrderLine(models.Model):
    order = ParentalKey(Order, on_delete=models.CASCADE, related_name="lines")
    menu_item = models.ForeignKey(
        MenuItem, on_delete=models.PROTECT, related_name="order_lines", verbose_name="plat de la semaine"
    )
    # Snapshot at order time, so that a later price change does not modify past orders.
    dish = models.ForeignKey(Dish, on_delete=models.PROTECT, related_name="order_lines", editable=False)
    dish_name = models.CharField(max_length=120, editable=False)
    unit_price = models.DecimalField(max_digits=6, decimal_places=2, editable=False)
    quantity = models.PositiveSmallIntegerField(
        "plats (de 5 portions)", validators=[MinValueValidator(1), MaxValueValidator(MAX_DISHES_PER_WEEK)]
    )
    slot = models.PositiveSmallIntegerField(
        "créneau de retrait", choices=[(1, "Créneau 1"), (2, "Créneau 2")], default=1
    )

    panels = [FieldRowPanel([FieldPanel("menu_item"), FieldPanel("quantity"), FieldPanel("slot")])]

    class Meta:
        verbose_name = "plat commandé"
        verbose_name_plural = "plats commandés"

    def __str__(self):
        return f"{self.quantity} plat(s) × {self.dish_name}"

    @property
    def portions(self) -> int:
        return self.quantity * PORTIONS_PER_DISH

    def save(self, *args, **kwargs):
        if self.menu_item_id and (not self.dish_id or self.dish_id != self.menu_item.dish_id):
            self.dish = self.menu_item.dish
            self.dish_name = self.menu_item.dish.name
            self.unit_price = self.menu_item.unit_price
        if self.unit_price is None:
            self.unit_price = self.menu_item.unit_price
        if not self.dish_name:
            self.dish_name = self.menu_item.dish.name
        super().save(*args, **kwargs)

    @property
    def line_total(self) -> Decimal:
        return self.unit_price * self.quantity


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
