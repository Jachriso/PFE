"""Back-office (Wagtail): catalogue menu (dishes, ingredients, price scale, providers, allergens, tastes)."""
from wagtail.snippets.models import register_snippet
from wagtail.snippets.views.snippets import SnippetViewSet, SnippetViewSetGroup

from .models import Allergen, Dish, Ingredient, PricingSettings, Provider, Tag


class DishViewSet(SnippetViewSet):
    model = Dish
    icon = "doc-full"
    menu_label = "Plats"
    list_display = ["name", "category", "provider", "price", "computed_price", "is_vegan", "is_active"]
    list_filter = ["category", "provider", "is_active", "is_vegan", "is_halal", "tags", "allergens"]
    search_fields = ["name", "description", "ingredients"]
    list_export = [
        "name", "provider", "price", "computed_price", "cost_ingredients", "cost_labour", "cost_box", "cost_charges",
        "calories_kcal", "proteins_g", "is_vegetarian", "is_vegan", "is_halal",
    ]
    export_filename = "cabas_plats"


class IngredientViewSet(SnippetViewSet):
    model = Ingredient
    icon = "list-ul"
    menu_label = "Ingrédients"
    list_display = ["name", "pack_label", "pack_quantity", "unit", "pack_price_ht", "price_source", "price_checked_on"]
    list_filter = ["unit", "keeps_after_opening"]
    search_fields = ["name", "pack_label", "price_source"]
    list_export = ["name", "pack_label", "pack_quantity", "unit", "pack_price_ht", "vat_rate", "price_source", "price_checked_on"]
    export_filename = "cabas_ingredients"


class PricingSettingsViewSet(SnippetViewSet):
    model = PricingSettings
    icon = "cogs"
    menu_label = "Barème des prix"
    list_display = ["__str__", "student_dish_price", "hourly_rate", "minutes_per_portion", "reference_dishes"]


class ProviderViewSet(SnippetViewSet):
    model = Provider
    icon = "site"
    menu_label = "Prestataires"
    list_display = ["name", "contact_name", "email", "phone", "is_active"]
    search_fields = ["name", "contact_name", "email"]


class AllergenViewSet(SnippetViewSet):
    model = Allergen
    icon = "warning"
    menu_label = "Allergènes"
    list_display = ["name", "code"]


class TagViewSet(SnippetViewSet):
    model = Tag
    icon = "tag"
    menu_label = "Goûts"
    list_display = ["name", "kind", "slug"]
    list_filter = ["kind"]


class CatalogueGroup(SnippetViewSetGroup):
    menu_label = "Catalogue"
    menu_icon = "folder-open-inverse"
    menu_order = 30
    items = (DishViewSet, IngredientViewSet, PricingSettingsViewSet, ProviderViewSet, AllergenViewSet, TagViewSet)


register_snippet(CatalogueGroup)
