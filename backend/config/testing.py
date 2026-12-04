"""Small factories shared by the test suites (python manage.py test)."""
from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from accounts.models import StudentProfile, User
from catalogue.models import Allergen, Diet, Dish, Provider, Tag
from ordering.models import CollectionPoint, DeliveryMode, MenuItem, WeeklyMenu

PASSWORD = "un-mot-de-passe-solide-42"


def make_catalogue():
    allergens = {code: Allergen.objects.create(code=code, name=code.capitalize()) for code in ["arachides", "gluten", "lait"]}
    tags = {slug: Tag.objects.create(slug=slug, name=slug.capitalize()) for slug in ["riz", "poulet", "epice", "pates", "legumineuses"]}
    provider = Provider.objects.create(name="Traiteur test")

    def dish(name, price, tag_slugs, allergen_codes=(), **flags):
        d = Dish.objects.create(provider=provider, name=name, price=Decimal(price), **flags)
        d.tags.set([tags[t] for t in tag_slugs])
        d.allergens.set([allergens[a] for a in allergen_codes])
        return d

    dishes = {
        "curry": dish("Curry de poulet", "22.00", ["poulet", "riz", "epice"], ["lait"], is_halal=True),
        "mafe": dish("Mafé", "22.50", ["poulet", "riz"], ["arachides"], is_halal=True),
        "chili": dish("Chili sin carne", "18.50", ["riz", "legumineuses", "epice"], is_vegan=True, is_halal=True),
        "gratin": dish("Gratin de pâtes", "19.50", ["pates"], ["gluten", "lait"], is_vegetarian=True),
        "sale": dish("Petit salé", "20.00", ["legumineuses"], contains_pork=True),
    }
    return provider, dishes, tags, allergens


def make_point(name="Point test"):
    return CollectionPoint.objects.create(
        name=name, address="1 rue du Test", postal_code="75015", city="Paris",
        latitude=Decimal("48.85"), longitude=Decimal("2.29"),
    )


def make_menu(provider, dishes, *, open=True, delivered=False, caps=None, week_offset=0, points=()):
    """A published menu. Prices of the dishes are for a dish of 5 portions; caps in dishes."""
    now = timezone.now()
    caps = caps or {}
    if delivered:
        deadline, delivery = now - timedelta(days=5), timezone.localdate() - timedelta(days=2)
        status = WeeklyMenu.Status.ARCHIVED
    else:
        deadline = now + timedelta(days=2) if open else now - timedelta(hours=1)
        delivery = timezone.localdate() + timedelta(days=4)
        status = WeeklyMenu.Status.PUBLISHED
    menu = WeeklyMenu.objects.create(
        provider=provider,
        week_start=timezone.localdate() + timedelta(days=7 * week_offset),
        order_deadline=deadline,
        delivery_date=delivery,
        second_delivery_date=delivery + timedelta(days=3),
        status=status,
        home_delivery_enabled=True,
        home_delivery_fee=Decimal("2.50"),
    )
    menu.collection_points.set(list(points))
    menu.save()  # ParentalManyToManyField: saved with the menu
    items = {}
    for position, (key, d) in enumerate(dishes.items()):
        items[key] = MenuItem.objects.create(menu=menu, dish=d, sort_order=position, max_dishes=caps.get(key))
    return menu, items


def make_student(email="etudiant@test.fr", *, diet=Diet.NONE, liked=(), allergens=(), point=None, budget="45",
                 dishes=2, tags=None):
    user = User.objects.create_user(email=email, password=PASSWORD, first_name="Camille", last_name="Test")
    profile = StudentProfile.objects.create(
        user=user, diet=diet, weekly_budget=Decimal(budget), dishes_per_week=dishes,
        delivery_mode=DeliveryMode.PICKUP, collection_point=point, onboarding_completed=True,
        address_line="3 rue des Lilas", postal_code="75011", city="Paris",
    )
    if tags:
        profile.liked_tags.set([tags[t] for t in liked])
    profile.allergens.set(list(allergens))
    return user
