"""Accounts: one user model for the three profiles of Cabas.

- student: anyone who signs up in the app (default);
- provider: a user linked to a Provider (Provider.members), sees the grouped orders;
- admin: a member of the team, with access to the Wagtail back-office (/cms/).
"""
from decimal import Decimal

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from wagtail.admin.panels import FieldPanel, FieldRowPanel, MultiFieldPanel

from catalogue.models import Diet
from ordering.models import DeliveryMode


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("L'adresse e-mail est obligatoire.")
        user = self.model(email=self.normalize_email(email), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if not extra_fields["is_staff"] or not extra_fields["is_superuser"]:
            raise ValueError("Un superutilisateur doit avoir is_staff=True et is_superuser=True.")
        return self._create_user(email, password, **extra_fields)


class User(AbstractUser):
    username = None
    email = models.EmailField("adresse e-mail", unique=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    class Meta:
        ordering = ["email"]
        verbose_name = "utilisateur"
        verbose_name_plural = "utilisateurs"

    def __str__(self):
        return self.get_full_name() or self.email

    @property
    def is_cabas_admin(self) -> bool:
        return self.is_active and (
            self.is_superuser or self.is_staff or self.has_perm("wagtailadmin.access_admin")
        )

    @property
    def role(self) -> str:
        if self.is_cabas_admin:
            return "admin"
        if self.providers.exists():
            return "provider"
        return "student"


class StudentProfile(models.Model):
    """Preferences of a student, filled in at sign-up and reused every week."""

    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name="student_profile", verbose_name="compte"
    )
    school = models.CharField("école / campus", max_length=120, blank=True)
    phone = models.CharField("téléphone", max_length=20, blank=True)
    diet = models.CharField("régime", max_length=20, choices=Diet.choices, default=Diet.NONE)
    allergens = models.ManyToManyField("catalogue.Allergen", blank=True, verbose_name="allergies")
    liked_tags = models.ManyToManyField(
        "catalogue.Tag", blank=True, related_name="fans", verbose_name="goûts préférés"
    )
    weekly_budget = models.DecimalField(
        "budget par semaine (€)",
        max_digits=6,
        decimal_places=2,
        default=Decimal("45.00"),
        validators=[MinValueValidator(Decimal("5")), MaxValueValidator(Decimal("300"))],
    )
    dishes_per_week = models.PositiveSmallIntegerField(
        "plats Cabas par semaine",
        default=2,
        validators=[MinValueValidator(1), MaxValueValidator(3)],
        help_text="1, 2 ou 3 plats de 5 portions, soit 5, 10 ou 15 repas.",
    )
    delivery_mode = models.CharField(
        "mode de remise préféré", max_length=20, choices=DeliveryMode.choices, default=DeliveryMode.PICKUP
    )
    collection_point = models.ForeignKey(
        "ordering.CollectionPoint",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="students",
        verbose_name="point relais préféré",
    )
    address_line = models.CharField("adresse", max_length=255, blank=True)
    postal_code = models.CharField("code postal", max_length=10, blank=True)
    city = models.CharField("ville", max_length=100, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    onboarding_completed = models.BooleanField("profil complété", default=False)
    created_at = models.DateTimeField("inscrit le", auto_now_add=True)
    updated_at = models.DateTimeField("modifié le", auto_now=True)

    panels = [
        FieldPanel("user", read_only=True),
        MultiFieldPanel(
            [
                FieldRowPanel([FieldPanel("school"), FieldPanel("phone")]),
                FieldPanel("diet"),
                FieldPanel("allergens"),
                FieldPanel("liked_tags"),
                FieldRowPanel([FieldPanel("weekly_budget"), FieldPanel("dishes_per_week")]),
            ],
            heading="Préférences",
        ),
        MultiFieldPanel(
            [
                FieldRowPanel([FieldPanel("delivery_mode"), FieldPanel("collection_point")]),
                FieldPanel("address_line"),
                FieldRowPanel([FieldPanel("postal_code"), FieldPanel("city")]),
            ],
            heading="Remise des repas",
        ),
        FieldPanel("onboarding_completed"),
    ]

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "profil étudiant"
        verbose_name_plural = "profils étudiants"

    def __str__(self):
        return str(self.user)

    @property
    def meals_per_week(self) -> int:
        """Meals covered by Cabas: 5 portions per dish."""
        from catalogue.models import PORTIONS_PER_DISH

        return self.dishes_per_week * PORTIONS_PER_DISH

    @property
    def budget_per_meal(self) -> Decimal:
        """Weekly budget ÷ meals Cabas (e.g. 40 € ÷ (2 plats × 5) = 4,00 € par repas)."""
        return (self.weekly_budget / self.meals_per_week).quantize(Decimal("0.01"))

    # Columns of the back-office list (Étudiants) and of its exports: active orders, all weeks, or
    # one month when the list is filtered by month (totals_month = "2026-12", set by the list).

    totals_month = ""

    def order_totals(self) -> dict:
        if getattr(self, "_order_totals_month", None) != self.totals_month:
            from ordering.filters import month_lookup
            from ordering.models import Order

            orders = list(
                Order.objects.filter(
                    student_id=self.user_id, status=Order.Status.CONFIRMED,
                    **month_lookup("menu__", self.totals_month),
                ).prefetch_related("lines")
            )
            self._order_totals_month = self.totals_month
            paid = sum((o.dishes_price for o in orders), Decimal("0"))
            cost = sum((o.preparation_cost for o in orders), Decimal("0"))
            self._order_totals = {
                "orders": len(orders), "portions": sum(o.portions for o in orders),
                "paid": paid, "cost": cost, "gap": paid - cost,
            }
        return self._order_totals

    def orders_count(self) -> int:
        return self.order_totals()["orders"]

    orders_count.short_description = "commandes"

    def portions_ordered(self) -> int:
        return self.order_totals()["portions"]

    portions_ordered.short_description = "portions"

    def paid(self) -> Decimal:
        return self.order_totals()["paid"]

    paid.short_description = "payé (€)"

    def cost(self) -> Decimal:
        return self.order_totals()["cost"]

    cost.short_description = "coût préparation (€)"

    def gap(self) -> Decimal:
        return self.order_totals()["gap"]

    gap.short_description = "écart (€)"

    @property
    def full_address(self) -> str:
        parts = [self.address_line, f"{self.postal_code} {self.city}".strip()]
        return ", ".join(p for p in parts if p)


def get_profile(user: User) -> StudentProfile:
    """Profile of a user, created on first access."""
    profile, _ = StudentProfile.objects.get_or_create(user=user)
    return profile
