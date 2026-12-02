"""Catalogue: external providers (prestataires) and the dishes they cook.

The dish carries everything the student needs to choose safely: price, diets,
the 14 regulated allergens (INCO regulation 1169/2011), nutrition, storage.
Tags (épicé, riz, cuisine asiatique...) feed the recommendation engine.
"""
from decimal import Decimal

from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from wagtail.admin.panels import FieldPanel, FieldRowPanel, MultiFieldPanel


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


class Dish(models.Model):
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
    price = models.DecimalField(
        "prix étudiant (€)",
        max_digits=6,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.50"))],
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
                FieldRowPanel([FieldPanel("price"), FieldPanel("portion_grams")]),
            ],
            heading="Le plat",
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
        super().save(*args, **kwargs)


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
