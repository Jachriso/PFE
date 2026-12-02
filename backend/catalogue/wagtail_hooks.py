"""Back-office (Wagtail): catalogue menu (dishes, providers, allergens, tastes)."""
from wagtail.snippets.models import register_snippet
from wagtail.snippets.views.snippets import SnippetViewSet, SnippetViewSetGroup

from .models import Allergen, Dish, Provider, Tag


class DishViewSet(SnippetViewSet):
    model = Dish
    icon = "doc-full"
    menu_label = "Plats"
    list_display = ["name", "provider", "price", "is_vegetarian", "is_vegan", "is_halal", "is_active"]
    list_filter = ["provider", "is_active", "is_vegetarian", "is_vegan", "is_halal", "tags", "allergens"]
    search_fields = ["name", "description", "ingredients"]
    list_export = ["name", "provider", "price", "calories_kcal", "proteins_g", "is_vegetarian", "is_vegan", "is_halal"]
    export_filename = "cabas_plats"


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
    items = (DishViewSet, ProviderViewSet, AllergenViewSet, TagViewSet)


register_snippet(CatalogueGroup)
