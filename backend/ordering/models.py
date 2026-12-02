"""Ordering: the weekly cycle of Cabas.

1. The team publishes the menu of the week (WeeklyMenu + MenuItem), cooked by one provider.
2. Students order before the deadline (Order + OrderLine), one order per student and per week,
   which they can change or cancel until the deadline.
3. After the deadline, orders are grouped and sent to the provider (see services.production_summary).
4. Dishes are delivered to a collection point or at home; students rate them (Rating)
   and can report a problem (Issue).
"""
from datetime import date
from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q, Sum
from django.utils import timezone
from modelcluster.fields import ParentalKey
from modelcluster.models import ClusterableModel
from wagtail.admin.panels import FieldPanel, FieldRowPanel, InlinePanel, MultiFieldPanel
from wagtail.models import Orderable

from catalogue.models import Dish, Provider

MAX_PORTIONS_PER_ORDER = 14


class DeliveryMode(models.TextChoices):
    PICKUP = "pickup", "Point de collecte"
    HOME = "home", "Livraison à domicile"


class CollectionPoint(models.Model):
    name = models.CharField("nom", max_length=120)
    address = models.CharField("adresse", max_length=255)
    postal_code = models.CharField("code postal", max_length=10)
    city = models.CharField("ville", max_length=100, default="Paris")
    latitude = models.DecimalField("latitude", max_digits=9, decimal_places=6)
    longitude = models.DecimalField("longitude", max_digits=9, decimal_places=6)
    opening_hours = models.CharField("horaires de retrait", max_length=200, blank=True)
    instructions = models.TextField("consignes de retrait", blank=True)
    is_active = models.BooleanField("actif", default=True)

    panels = [
        FieldPanel("name"),
        FieldPanel("address"),
        FieldRowPanel([FieldPanel("postal_code"), FieldPanel("city")]),
        FieldRowPanel([FieldPanel("latitude"), FieldPanel("longitude")]),
        FieldPanel("opening_hours"),
        FieldPanel("instructions"),
        FieldPanel("is_active"),
    ]

    class Meta:
        ordering = ["name"]
        verbose_name = "point de collecte"
        verbose_name_plural = "points de collecte"

    def __str__(self):
        return self.name

    @property
    def full_address(self):
        return f"{self.address}, {self.postal_code} {self.city}"


class WeeklyMenu(ClusterableModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Brouillon"
        PUBLISHED = "published", "Publié (commandes ouvertes)"
        SENT = "sent", "Envoyé au prestataire"
        ARCHIVED = "archived", "Archivé"

    provider = models.ForeignKey(
        Provider, on_delete=models.PROTECT, related_name="menus", verbose_name="prestataire"
    )
    title = models.CharField(
        "titre", max_length=120, blank=True, help_text="Facultatif, ex. « Menu d'hiver »."
    )
    week_start = models.DateField("semaine du (lundi)")
    order_deadline = models.DateTimeField("date limite de commande")
    delivery_date = models.DateField("date de livraison / retrait")
    delivery_window = models.CharField("créneau", max_length=60, default="17h – 20h", blank=True)
    home_delivery_enabled = models.BooleanField("livraison à domicile possible", default=True)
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
                FieldRowPanel([FieldPanel("home_delivery_enabled"), FieldPanel("home_delivery_fee")]),
                FieldPanel("status"),
                FieldPanel("notes"),
            ],
            heading="La semaine",
        ),
        InlinePanel("items", heading="Plats proposés", label="Plat"),
    ]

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
    max_portions = models.PositiveIntegerField(
        "portions maximum", null=True, blank=True, help_text="Capacité du prestataire. Vide = illimité."
    )

    panels = [FieldPanel("dish"), FieldRowPanel([FieldPanel("price"), FieldPanel("max_portions")])]

    class Meta(Orderable.Meta):
        verbose_name = "plat proposé"
        verbose_name_plural = "plats proposés"
        constraints = [models.UniqueConstraint(fields=["menu", "dish"], name="dish_once_per_menu")]

    def __str__(self):
        return f"{self.dish} ({self.menu})"

    @property
    def unit_price(self) -> Decimal:
        return self.price if self.price is not None else self.dish.price

    def ordered_portions(self, exclude_order=None) -> int:
        lines = OrderLine.objects.filter(menu_item=self, order__status=Order.Status.CONFIRMED)
        if exclude_order is not None:
            lines = lines.exclude(order=exclude_order)
        return lines.aggregate(total=Sum("quantity"))["total"] or 0

    def remaining_portions(self, exclude_order=None) -> int | None:
        if self.max_portions is None:
            return None
        return max(self.max_portions - self.ordered_portions(exclude_order), 0)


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
        verbose_name="point de collecte",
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
    def portions(self) -> int:
        return sum(line.quantity for line in self.lines.all())

    def recompute_total(self, save: bool = True) -> Decimal:
        lines_total = sum((line.unit_price * line.quantity for line in self.lines.all()), Decimal("0"))
        self.total = (lines_total + (self.delivery_fee or 0)).quantize(Decimal("0.01"))
        if save:
            self.save(update_fields=["total", "updated_at"])
        return self.total

    def tracking(self, today: date | None = None) -> tuple[str, str]:
        """Status shown to the student, derived from the menu dates (code, label)."""
        if self.status == self.Status.CANCELLED:
            return "cancelled", "Annulée"
        if self.menu.is_open:
            return "editable", "Confirmée, modifiable"
        today = today or timezone.localdate()
        if today < self.menu.delivery_date:
            return "preparing", "En préparation"
        if today == self.menu.delivery_date:
            if self.delivery_mode == DeliveryMode.HOME:
                return "today", "Livraison aujourd'hui"
            return "today", "À récupérer aujourd'hui"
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
        "portions", validators=[MinValueValidator(1), MaxValueValidator(MAX_PORTIONS_PER_ORDER)]
    )

    panels = [FieldRowPanel([FieldPanel("menu_item"), FieldPanel("quantity")])]

    class Meta:
        verbose_name = "plat commandé"
        verbose_name_plural = "plats commandés"

    def __str__(self):
        return f"{self.quantity} × {self.dish_name}"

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
