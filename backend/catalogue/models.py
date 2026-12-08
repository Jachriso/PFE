"""Catalogue: external providers (prestataires) and the dishes they cook.

The dish carries everything the student needs to choose safely: price, diets,
the 14 regulated allergens (INCO regulation 1169/2011), nutrition, storage.
Tags (épicé, riz, cuisine asiatique...) feed the recommendation engine.

A dish is sold as a "plat" of PORTIONS_PER_DISH portions (5 meals). Its cost is computed
from its ingredients (Ingredient + DishIngredient) and the price scale shared by all
the dishes (PricingSettings), as in the "Recettes" tab of the economic model (Excel v5).
"""
from decimal import ROUND_HALF_UP, Decimal

from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from modelcluster.fields import ParentalKey
from modelcluster.models import ClusterableModel
from wagtail.admin.panels import FieldPanel, FieldRowPanel, InlinePanel, MultiFieldPanel

PORTIONS_PER_DISH = 5  # one order = one dish of 5 portions (5 meals)
CENT = Decimal("0.01")


class Diet(models.TextChoices):
    NONE = "none", "Sans restriction"
    VEGETARIAN = "vegetarian", "Végétarien"
    VEGAN = "vegan", "Végétalien (vegan)"
    NO_PORK = "no_pork", "Sans porc"
    HALAL = "halal", "Halal"


class Allergen(models.Model):
    code = models.SlugField("code", max_length=40, unique=True)
    name = models.CharField("nom", max_length=80)

    class Meta:
        ordering = ["name"]
        verbose_name = "allergène"
        verbose_name_plural = "allergènes"

    def __str__(self):
        return self.name


class Tag(models.Model):
    """A characteristic of a dish that a student can like (used for recommendations)."""

    class Kind(models.TextChoices):
        BASE = "base", "Base / féculent"
        PROTEIN = "protein", "Protéine"
        CUISINE = "cuisine", "Cuisine"
        STYLE = "style", "Style"

    slug = models.SlugField("identifiant", max_length=40, unique=True)
    name = models.CharField("nom", max_length=60)
    kind = models.CharField("famille", max_length=20, choices=Kind.choices, default=Kind.STYLE)

    panels = [FieldPanel("name"), FieldPanel("slug"), FieldPanel("kind")]

    class Meta:
        ordering = ["kind", "name"]
        verbose_name = "goût"
        verbose_name_plural = "goûts"

    def __str__(self):
        return self.name


class Provider(models.Model):
    """External caterer that cooks the dishes ordered by the students."""

    name = models.CharField("nom", max_length=120)
    contact_name = models.CharField("contact", max_length=120, blank=True)
    email = models.EmailField("e-mail", blank=True)
    phone = models.CharField("téléphone", max_length=30, blank=True)
    address = models.CharField("adresse", max_length=255, blank=True)
    siret = models.CharField("SIRET", max_length=20, blank=True)
    notes = models.TextField("notes internes", blank=True)
    is_active = models.BooleanField("actif", default=True)
    members = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name="providers",
        verbose_name="comptes du prestataire",
        help_text="Ces comptes voient les commandes groupées dans l'espace prestataire de l'appli.",
    )

    panels = [
        FieldPanel("name"),
        FieldRowPanel([FieldPanel("contact_name"), FieldPanel("phone")]),
        FieldRowPanel([FieldPanel("email"), FieldPanel("siret")]),
        FieldPanel("address"),
        FieldPanel("members", widget=forms.CheckboxSelectMultiple),
        FieldPanel("notes"),
        FieldPanel("is_active"),
    ]

    class Meta:
        ordering = ["name"]
        verbose_name = "prestataire"
        verbose_name_plural = "prestataires"

    def __str__(self):
        return self.name


DEFAULT_STUDENT_DISH_PRICE = Decimal("15.00")  # fixed price of a dish for the student (3 € a meal)


class PricingSettings(models.Model):
    """Price scale shared by all the dishes (one row, edited in the back-office).

    Two prices for a dish of 5 portions:
    - the price paid by the student: the same for every dish (student_dish_price), simple to
      understand. It is set by the team (economic model), not computed;
    - the price paid to the caterer: each dish's own cost (Dish.price), computed from its
      ingredients and the scale below. Cabas pays the difference when it costs more than the
      student pays (launch phase), and keeps it when it costs less.

    Default values of the scale: economic model v5 (professional caterer paid 20 €/h, 12 dishes a week).
    """

    student_dish_price = models.DecimalField(
        "prix fixe d'un plat pour l'étudiant (€)", max_digits=6, decimal_places=2,
        default=DEFAULT_STUDENT_DISH_PRICE, validators=[MinValueValidator(Decimal("0.50"))],
        help_text="Le même pour tous les plats de 5 portions (15 € = 3 € le repas). Fixé par l'équipe "
        "(modèle de rentabilité) ; s'applique aux nouvelles commandes.",
    )

    hourly_rate = models.DecimalField(
        "taux horaire du traiteur (€/h)", max_digits=6, decimal_places=2, default=Decimal("20.00"),
        help_text="Ce que garde le traiteur par heure : les cotisations sont ajoutées au prix.",
    )
    minutes_per_portion = models.DecimalField(
        "minutes de travail par portion", max_digits=5, decimal_places=2, default=Decimal("3.00"),
        help_text="À chronométrer avec un traiteur. 1 minute de plus par portion ≈ +0,40 € par repas.",
    )
    fixed_hours_per_week = models.DecimalField(
        "temps fixe par semaine (h)", max_digits=5, decimal_places=2, default=Decimal("1.50"),
        help_text="Approvisionnement, mise en place, nettoyage, livraisons aux points relais.",
    )
    reference_dishes = models.PositiveSmallIntegerField(
        "plats de référence par semaine", default=12,
        help_text="Volume sur lequel le temps fixe est réparti pour fixer le prix (12 plats = 60 portions). "
        "Ce n'est pas un minimum : le minimum est le seuil du menu de la semaine.",
    )
    contributions_rate = models.DecimalField(
        "cotisations sur le chiffre d'affaires", max_digits=5, decimal_places=4, default=Decimal("0.1250"),
        help_text="Micro-entrepreneur, vente : 12,3 % de cotisations + 0,2 % de formation professionnelle.",
    )
    box_price = models.DecimalField(
        "prix d'une boîte TTC (€)", max_digits=5, decimal_places=3, default=Decimal("0.127"),
        help_text="Boîte carton 750 ml, lot de 500 à 52,90 € HT chez Metro, TVA 20 %.",
    )
    waste_rate = models.DecimalField(
        "ratés et pertes (% du coût des ingrédients)", max_digits=5, decimal_places=4, default=Decimal("0.0300")
    )
    payment_fee_rate = models.DecimalField(
        "frais de paiement", max_digits=5, decimal_places=4, default=Decimal("0.0250"),
        help_text="Prestataire de paiement (Stripe), environ 2,2 % arrondi à 2,5 %.",
    )

    panels = [
        FieldPanel("student_dish_price"),
        FieldRowPanel([FieldPanel("hourly_rate"), FieldPanel("minutes_per_portion")]),
        FieldRowPanel([FieldPanel("fixed_hours_per_week"), FieldPanel("reference_dishes")]),
        FieldRowPanel([FieldPanel("contributions_rate"), FieldPanel("payment_fee_rate")]),
        FieldRowPanel([FieldPanel("box_price"), FieldPanel("waste_rate")]),
    ]

    class Meta:
        verbose_name = "barème des prix"
        verbose_name_plural = "barème des prix"

    def __str__(self):
        return "Barème des prix"

    @classmethod
    def load(cls) -> "PricingSettings":
        return cls.objects.order_by("pk").first() or cls.objects.create()

    @classmethod
    def student_price(cls) -> Decimal:
        """Fixed price of a dish for the student (without creating the row)."""
        settings = cls.objects.order_by("pk").only("student_dish_price").first()
        return settings.student_dish_price if settings else DEFAULT_STUDENT_DISH_PRICE

    def labour_per_portion(self) -> Decimal:
        """Work time of one portion, fixed time of the week included, times the hourly rate."""
        reference_portions = max(self.reference_dishes, 1) * PORTIONS_PER_DISH
        hours = self.fixed_hours_per_week / reference_portions + self.minutes_per_portion / 60
        return hours * self.hourly_rate

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        for dish in Dish.objects.all():
            dish.refresh_costs()


class Ingredient(models.Model):
    """An ingredient as the caterer buys it (professional pack, Metro or wholesaler price)."""

    class Unit(models.TextChoices):
        GRAM = "g", "grammes"
        ML = "ml", "millilitres"
        PIECE = "piece", "pièces"
        PORTION = "portion", "portions (forfait)"

    name = models.CharField("ingrédient", max_length=120)
    pack_label = models.CharField("format acheté", max_length=80, blank=True, help_text="Ex. « sac 5 kg ».")
    pack_quantity = models.DecimalField(
        "quantité dans le paquet", max_digits=9, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )
    unit = models.CharField("unité", max_length=10, choices=Unit.choices, default=Unit.GRAM)
    pack_price_ht = models.DecimalField(
        "prix du paquet HT (€)", max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal("0"))]
    )
    vat_rate = models.DecimalField(
        "TVA payée", max_digits=5, decimal_places=4, default=Decimal("0.0550"),
        help_text="5,5 % sur l'alimentation. Un micro-entrepreneur ne la récupère pas. 0 si le traiteur la récupère.",
    )
    keeps_after_opening = models.BooleanField(
        "le reste se garde", default=True,
        help_text="Décoché : à utiliser sous 72 h une fois ouvert (conserve, brique, fromage râpé).",
    )
    price_source = models.CharField(
        "magasin du relevé", max_length=120, blank=True, help_text="Vide = prix estimé, pas encore relevé."
    )
    price_checked_on = models.DateField("date du relevé", null=True, blank=True)

    panels = [
        FieldRowPanel([FieldPanel("name"), FieldPanel("pack_label")]),
        FieldRowPanel([FieldPanel("pack_quantity"), FieldPanel("unit")]),
        FieldRowPanel([FieldPanel("pack_price_ht"), FieldPanel("vat_rate")]),
        FieldPanel("keeps_after_opening"),
        FieldRowPanel([FieldPanel("price_source"), FieldPanel("price_checked_on")]),
    ]

    class Meta:
        ordering = ["name"]
        verbose_name = "ingrédient"
        verbose_name_plural = "ingrédients"
        constraints = [models.UniqueConstraint(fields=["name", "pack_label"], name="one_ingredient_per_pack")]

    def __str__(self):
        return f"{self.name} ({self.pack_label})" if self.pack_label else self.name

    @property
    def pack_price_ttc(self) -> Decimal:
        return self.pack_price_ht * (1 + self.vat_rate)

    @property
    def is_estimate(self) -> bool:
        return self.price_checked_on is None

    def cost_of(self, quantity: Decimal) -> Decimal:
        return self.pack_price_ttc * Decimal(quantity) / self.pack_quantity

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        for dish in Dish.objects.filter(recipe_lines__ingredient=self).distinct():
            dish.refresh_costs()


class Dish(ClusterableModel):
    class Category(models.TextChoices):
        MEAT = "meat", "Viande"
        FISH = "fish", "Poisson"
        VEGETARIAN = "vegetarian", "Végétarien"

    provider = models.ForeignKey(
        Provider, on_delete=models.PROTECT, related_name="dishes", verbose_name="prestataire"
    )
    name = models.CharField("nom du plat", max_length=120)
    description = models.TextField("description", blank=True)
    image = models.ForeignKey(
        "wagtailimages.Image",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="photo",
    )
    category = models.CharField(
        "catégorie", max_length=12, choices=Category.choices, default=Category.MEAT,
        help_text="Pour composer la carte : 2 plats viande, 2 plats poisson, 4 plats végétariens. "
        "Un plat végétarien est classé végétarien automatiquement.",
    )
    price = models.DecimalField(
        "prix payé au traiteur pour le plat de 5 portions (€)",
        max_digits=6,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.50"))],
        help_text="Coût réel du plat pour Cabas. Reprenez ou arrondissez le prix calculé ci-dessous. "
        "L'étudiant, lui, paie le prix fixe du barème des prix.",
    )
    # Costs per portion, computed from the recipe and the price scale (see refresh_costs).
    cost_ingredients = models.DecimalField(
        "ingrédients par portion (€)", max_digits=6, decimal_places=2, null=True, blank=True, editable=False
    )
    cost_labour = models.DecimalField(
        "main-d'œuvre par portion (€)", max_digits=6, decimal_places=2, null=True, blank=True, editable=False
    )
    cost_box = models.DecimalField(
        "boîte par portion (€)", max_digits=6, decimal_places=2, null=True, blank=True, editable=False
    )
    cost_charges = models.DecimalField(
        "cotisations et frais par portion (€)", max_digits=6, decimal_places=2, null=True, blank=True, editable=False
    )
    computed_price = models.DecimalField(
        "prix calculé du plat (€)", max_digits=6, decimal_places=2, null=True, blank=True, editable=False,
        help_text="Calculé à partir des ingrédients et du barème. Vide tant que la recette n'est pas saisie.",
    )
    portion_grams = models.PositiveSmallIntegerField("portion (g)", null=True, blank=True)
    calories_kcal = models.PositiveSmallIntegerField("énergie (kcal)", null=True, blank=True)
    proteins_g = models.DecimalField(
        "protéines (g)", max_digits=5, decimal_places=1, null=True, blank=True
    )
    ingredients = models.TextField("ingrédients", blank=True)
    is_vegetarian = models.BooleanField("végétarien", default=False)
    is_vegan = models.BooleanField("végétalien (vegan)", default=False)
    contains_pork = models.BooleanField("contient du porc", default=False)
    is_halal = models.BooleanField(
        "compatible halal",
        default=False,
        help_text="Viande certifiée halal par le prestataire, ou plat sans viande ni alcool.",
    )
    allergens = models.ManyToManyField(Allergen, blank=True, verbose_name="allergènes")
    tags = models.ManyToManyField(Tag, blank=True, related_name="dishes", verbose_name="goûts")
    shelf_life_days = models.PositiveSmallIntegerField(
        "conservation au réfrigérateur (jours)", default=3
    )
    reheating = models.CharField("réchauffage", max_length=200, blank=True)
    is_active = models.BooleanField("disponible au catalogue", default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    panels = [
        MultiFieldPanel(
            [
                FieldPanel("provider"),
                FieldPanel("name"),
                FieldPanel("description"),
                FieldPanel("image"),
                FieldRowPanel([FieldPanel("category"), FieldPanel("price"), FieldPanel("portion_grams")]),
            ],
            heading="Le plat",
        ),
        MultiFieldPanel(
            [
                InlinePanel("recipe_lines", label="Ingrédient", heading="Recette (pour une portion)"),
                FieldRowPanel(
                    [
                        FieldPanel("cost_ingredients", read_only=True),
                        FieldPanel("cost_labour", read_only=True),
                        FieldPanel("cost_box", read_only=True),
                        FieldPanel("cost_charges", read_only=True),
                    ]
                ),
                FieldPanel("computed_price", read_only=True),
            ],
            heading="Prix détaillé (calculé à l'enregistrement)",
        ),
        MultiFieldPanel(
            [
                FieldRowPanel(
                    [
                        FieldPanel("is_vegetarian"),
                        FieldPanel("is_vegan"),
                        FieldPanel("contains_pork"),
                        FieldPanel("is_halal"),
                    ]
                ),
                FieldPanel("allergens", widget=forms.CheckboxSelectMultiple),
                FieldPanel("ingredients"),
            ],
            heading="Régimes et allergènes",
        ),
        MultiFieldPanel(
            [
                FieldPanel("tags", widget=forms.CheckboxSelectMultiple),
                FieldRowPanel([FieldPanel("calories_kcal"), FieldPanel("proteins_g")]),
                FieldRowPanel([FieldPanel("shelf_life_days"), FieldPanel("reheating")]),
            ],
            heading="Goûts, nutrition, conservation",
        ),
        FieldPanel("is_active"),
    ]

    class Meta:
        ordering = ["name"]
        verbose_name = "plat"
        verbose_name_plural = "plats"

    def __str__(self):
        return self.name

    def clean(self):
        if self.contains_pork and (self.is_vegetarian or self.is_vegan):
            raise ValidationError("Un plat végétarien ne peut pas contenir de porc.")

    def save(self, *args, **kwargs):
        # Keep the diet flags consistent: vegan implies vegetarian, vegetarian implies no pork.
        if self.is_vegan:
            self.is_vegetarian = True
        if self.is_vegetarian:
            self.contains_pork = False
            self.category = self.Category.VEGETARIAN
        elif self.category == self.Category.VEGETARIAN:
            self.category = self.Category.MEAT  # not vegetarian any more
        super().save(*args, **kwargs)  # also saves the recipe lines (modelcluster)
        self.refresh_costs()

    @property
    def price_per_meal(self) -> Decimal:
        return (self.price / PORTIONS_PER_DISH).quantize(CENT, ROUND_HALF_UP)

    def price_breakdown(self, settings: "PricingSettings | None" = None) -> dict | None:
        """Cost of one portion, line by line, and the price of the dish (economic model v5).

            ingredients = sum(pack price TTC × quantity / pack quantity) × (1 + waste)
            labour      = (fixed time / reference portions + minutes per portion / 60) × hourly rate
            box         = price of one box
            meal price  = (ingredients + labour + box) / (1 − contributions) × (1 + payment fee)
            dish price  = meal price × 5
        """
        lines = list(self.recipe_lines.select_related("ingredient"))
        if not lines:
            return None
        settings = settings or PricingSettings.load()
        ingredients = sum((line.cost for line in lines), Decimal("0")) * (1 + settings.waste_rate)
        labour = settings.labour_per_portion()
        box = settings.box_price
        cost = ingredients + labour + box
        meal = cost / (1 - settings.contributions_rate) * (1 + settings.payment_fee_rate)
        return {
            "ingredients": ingredients.quantize(CENT, ROUND_HALF_UP),
            "labour": labour.quantize(CENT, ROUND_HALF_UP),
            "box": box.quantize(CENT, ROUND_HALF_UP),
            "charges": (meal - cost).quantize(CENT, ROUND_HALF_UP),
            "meal_price": meal.quantize(CENT, ROUND_HALF_UP),
            "dish_price": (meal * PORTIONS_PER_DISH).quantize(CENT, ROUND_HALF_UP),
        }

    def refresh_costs(self) -> None:
        """Store the price breakdown on the dish (shown in the back-office and the app)."""
        if not self.pk:
            return
        b = self.price_breakdown()
        values = {
            "cost_ingredients": b and b["ingredients"],
            "cost_labour": b and b["labour"],
            "cost_box": b and b["box"],
            "cost_charges": b and b["charges"],
            "computed_price": b and b["dish_price"],
        }
        Dish.objects.filter(pk=self.pk).update(**values)
        for key, value in values.items():
            setattr(self, key, value)


class DishIngredient(models.Model):
    """One line of a recipe: how much of an ingredient goes into one portion."""

    dish = ParentalKey(Dish, on_delete=models.CASCADE, related_name="recipe_lines")
    ingredient = models.ForeignKey(
        Ingredient, on_delete=models.PROTECT, related_name="recipe_lines", verbose_name="ingrédient"
    )
    quantity_per_portion = models.DecimalField(
        "quantité par portion", max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))],
        help_text="Dans l'unité de l'ingrédient (grammes, ml, pièces, ou 1 pour un forfait).",
    )

    panels = [FieldRowPanel([FieldPanel("ingredient"), FieldPanel("quantity_per_portion")])]

    class Meta:
        verbose_name = "ingrédient de la recette"
        verbose_name_plural = "recette"
        constraints = [models.UniqueConstraint(fields=["dish", "ingredient"], name="ingredient_once_per_dish")]

    def __str__(self):
        return f"{self.quantity_per_portion} {self.ingredient.get_unit_display()} de {self.ingredient.name}"

    @property
    def cost(self) -> Decimal:
        """Cost of this ingredient in one portion, TTC."""
        return self.ingredient.cost_of(self.quantity_per_portion)


def diet_allows(dish: Dish, diet: str) -> bool:
    """Hard rule: can a student with this diet eat this dish?"""
    if diet == Diet.VEGETARIAN:
        return dish.is_vegetarian or dish.is_vegan
    if diet == Diet.VEGAN:
        return dish.is_vegan
    if diet == Diet.NO_PORK:
        return not dish.contains_pork
    if diet == Diet.HALAL:
        return dish.is_halal
    return True
