"""Demo data for Cabas: allergens, tastes, one provider, 14 dishes, 4 collection points,
4 weekly menus (2 delivered, 1 open, 1 draft), demo accounts, orders, ratings and the
editorial pages.

    python manage.py seed_demo            # once, on an empty database
    python manage.py seed_demo --reset    # erase the business data and start again

All the names, places and people are fictitious (demo data).
"""
import os
import random
from datetime import datetime, time, timedelta
from decimal import Decimal

from allauth.account.models import EmailAddress
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from wagtail.models import Page, Site

from accounts.models import StudentProfile, User
from catalogue.models import Allergen, Diet, Dish, Provider, Tag
from cms.models import ContentPage
from ordering.models import (
    CollectionPoint,
    DeliveryMode,
    Issue,
    MenuItem,
    Order,
    OrderLine,
    Rating,
    WeeklyMenu,
)

DEMO_DOMAIN = "cabas.local"
SYNTHETIC_DOMAIN = "demo.cabas.local"
PROVIDER_NAME = "Traiteur Bon Plan (démo)"

ALLERGENS = [
    ("gluten", "Gluten"), ("crustaces", "Crustacés"), ("oeufs", "Œufs"), ("poisson", "Poisson"),
    ("arachides", "Arachides"), ("soja", "Soja"), ("lait", "Lait"), ("fruits-a-coque", "Fruits à coque"),
    ("celeri", "Céleri"), ("moutarde", "Moutarde"), ("sesame", "Sésame"), ("sulfites", "Sulfites"),
    ("lupin", "Lupin"), ("mollusques", "Mollusques"),
]

TAGS = [
    ("riz", "Riz", Tag.Kind.BASE), ("pates", "Pâtes", Tag.Kind.BASE), ("semoule", "Semoule", Tag.Kind.BASE),
    ("pomme-de-terre", "Pommes de terre", Tag.Kind.BASE),
    ("poulet", "Poulet", Tag.Kind.PROTEIN), ("boeuf", "Bœuf", Tag.Kind.PROTEIN),
    ("poisson", "Poisson", Tag.Kind.PROTEIN), ("legumineuses", "Légumineuses", Tag.Kind.PROTEIN),
    ("fromage", "Fromage", Tag.Kind.PROTEIN),
    ("francaise", "Cuisine française", Tag.Kind.CUISINE), ("italienne", "Cuisine italienne", Tag.Kind.CUISINE),
    ("asiatique", "Cuisine asiatique", Tag.Kind.CUISINE), ("indienne", "Cuisine indienne", Tag.Kind.CUISINE),
    ("africaine", "Cuisine africaine", Tag.Kind.CUISINE), ("mexicaine", "Cuisine mexicaine", Tag.Kind.CUISINE),
    ("orientale", "Cuisine orientale", Tag.Kind.CUISINE),
    ("epice", "Épicé", Tag.Kind.STYLE), ("reconfortant", "Réconfortant", Tag.Kind.STYLE),
    ("leger", "Léger", Tag.Kind.STYLE), ("legumes", "Plein de légumes", Tag.Kind.STYLE),
]

# name, description, price, grams, kcal, proteins, diet, allergens, tags, ingredients, reheating
V, VG, PORK, HALAL = "vegetarian", "vegan", "pork", "halal"
DISHES = [
    ("Pâtes bolognaise", "Sauce tomate mijotée au bœuf haché, carottes et céleri.", "4.20", 400, 640, 31,
     {HALAL}, ["gluten", "celeri"], ["pates", "boeuf", "italienne", "reconfortant"],
     "Pâtes de blé, bœuf haché, tomates, carottes, céleri, oignons, huile d'olive.", "3 min au micro-ondes, couvert"),
    ("Curry de poulet, riz basmati", "Poulet mariné au yaourt et aux épices douces.", "4.40", 400, 610, 34,
     {HALAL}, ["lait"], ["riz", "poulet", "indienne", "epice"],
     "Poulet, riz basmati, yaourt, tomates, oignons, garam masala, gingembre.", "2 min 30 au micro-ondes"),
    ("Chili sin carne, riz", "Haricots rouges, maïs et poivrons relevés au cumin.", "3.70", 400, 540, 18,
     {VG, HALAL}, [], ["riz", "legumineuses", "mexicaine", "epice", "legumes"],
     "Haricots rouges, maïs, poivrons, tomates, riz, cumin, paprika.", "2 min 30 au micro-ondes"),
    ("Gratin de pâtes aux légumes", "Penne, courgettes et poivrons, béchamel gratinée.", "3.90", 380, 620, 22,
     {V, HALAL}, ["gluten", "lait"], ["pates", "fromage", "reconfortant", "legumes"],
     "Penne, courgettes, poivrons, béchamel, emmental.", "3 min au micro-ondes ou 10 min au four"),
    ("Curry de pois chiches et épinards, semoule", "Pois chiches et épinards au lait de coco.", "3.60", 400, 560, 19,
     {VG, HALAL}, ["gluten"], ["semoule", "legumineuses", "indienne", "epice", "legumes"],
     "Pois chiches, épinards, lait de coco, tomates, semoule de blé, curry.", "2 min 30 au micro-ondes"),
    ("Poulet basquaise, riz", "Poulet mijoté aux poivrons et piment d'Espelette.", "4.40", 400, 580, 33,
     {HALAL}, [], ["riz", "poulet", "francaise", "legumes"],
     "Poulet, poivrons, tomates, oignons, riz, piment d'Espelette.", "2 min 30 au micro-ondes"),
    ("Brandade de cabillaud", "Purée de pommes de terre et cabillaud, salade verte.", "4.60", 380, 520, 26,
     {HALAL}, ["poisson", "lait"], ["pomme-de-terre", "poisson", "francaise", "reconfortant"],
     "Cabillaud, pommes de terre, lait, ail, huile d'olive.", "3 min au micro-ondes"),
    ("Dal de lentilles corail, riz", "Lentilles corail au curcuma, tomates et coriandre.", "3.50", 400, 530, 21,
     {VG, HALAL}, ["moutarde"], ["riz", "legumineuses", "indienne", "epice"],
     "Lentilles corail, riz, tomates, curcuma, graines de moutarde, coriandre.", "2 min 30 au micro-ondes"),
    ("Mafé de poulet, riz", "Poulet à la sauce cacahuète, patate douce et carotte.", "4.50", 400, 690, 35,
     {HALAL}, ["arachides"], ["riz", "poulet", "africaine", "reconfortant"],
     "Poulet, pâte d'arachide, patate douce, carottes, tomates, riz.", "3 min au micro-ondes"),
    ("Lasagnes ricotta-épinards", "Lasagnes végétariennes, ricotta et épinards.", "4.10", 380, 600, 24,
     {V, HALAL}, ["gluten", "lait", "oeufs"], ["pates", "fromage", "italienne", "legumes"],
     "Pâtes aux œufs, ricotta, épinards, sauce tomate, mozzarella.", "3 min au micro-ondes ou 15 min au four"),
    ("Nouilles sautées au poulet", "Nouilles de blé, poulet, chou et carottes, sauce soja.", "4.30", 380, 590, 30,
     {HALAL}, ["gluten", "soja", "sesame"], ["pates", "poulet", "asiatique", "legumes"],
     "Nouilles de blé, poulet, chou, carottes, sauce soja, huile de sésame.", "2 min au micro-ondes"),
    ("Hachis parmentier", "Bœuf effiloché et purée maison gratinée.", "4.20", 400, 620, 30,
     {HALAL}, ["lait"], ["pomme-de-terre", "boeuf", "francaise", "reconfortant"],
     "Bœuf, pommes de terre, lait, beurre, oignons.", "3 min au micro-ondes"),
    ("Tajine de légumes, semoule", "Carottes, courgettes, pois chiches et raisins secs.", "3.60", 400, 510, 15,
     {VG, HALAL}, ["gluten", "sulfites"], ["semoule", "legumes", "orientale", "leger", "legumineuses"],
     "Carottes, courgettes, pois chiches, raisins secs, semoule de blé, ras-el-hanout.", "2 min 30 au micro-ondes"),
    ("Petit salé aux lentilles", "Lentilles vertes mijotées, palette et saucisse fumée.", "4.00", 400, 650, 34,
     {PORK}, ["sulfites", "celeri"], ["legumineuses", "francaise", "reconfortant"],
     "Lentilles vertes, palette de porc, saucisse fumée, carottes, oignons.", "3 min au micro-ondes"),
]

POINTS = [
    ("Campus Grenelle (démo)", "Quai de Grenelle", "75015", "Paris", "48.851600", "2.286500",
     "Jour de remise, 12h – 14h et 17h – 20h", "Hall d'accueil : présentez votre numéro de commande."),
    ("Maison des étudiants Paris 13 (démo)", "Avenue de France", "75013", "Paris", "48.830300", "2.377000",
     "Jour de remise, 17h – 20h", "Frigo Cabas au rez-de-chaussée, à côté de la cafétéria."),
    ("Cité universitaire (démo)", "Boulevard Jourdan", "75014", "Paris", "48.819500", "2.337800",
     "Jour de remise, 18h – 21h", "Accueil de la maison internationale."),
    ("Saint-Denis Université (démo)", "Rue de la Liberté", "93200", "Saint-Denis", "48.944900", "2.363700",
     "Jour de remise, 12h – 14h", "Local de l'association étudiante, bâtiment A."),
]

FIRST_NAMES = ["Inès", "Lucas", "Yasmine", "Hugo", "Chloé", "Mamadou", "Léa", "Nathan", "Sarah", "Adam",
               "Manon", "Rayan", "Emma", "Théo", "Aïcha", "Louis", "Jade", "Karim", "Zoé", "Enzo",
               "Lina", "Tom", "Fatou", "Maxime"]
LAST_NAMES = ["Bernard", "Diallo", "Moreau", "Nguyen", "Lefebvre", "Haddad", "Petit", "Garcia", "Roux",
              "Benali", "Fontaine", "Traoré", "Lambert", "Chevalier", "Mercier", "Kone"]
SCHOOLS = ["ECE Paris", "Université Paris Cité", "Sorbonne Université", "Université Paris 8", "IUT Paris"]

PAGES = [
    ("À propos de Cabas", "a-propos",
     "Cabas aide les étudiants à manger des repas complets toute la semaine, sans cuisiner, pour moins de 200 € par mois.",
     "<p>Cabas est né d'un constat de notre questionnaire : la moitié des étudiants interrogés sautent des repas au moins un jour par mois, d'abord par manque de temps et de fatigue, ensuite par manque d'argent.</p>"
     "<p>Chaque semaine, vous choisissez vos plats dans un menu préparé par un traiteur partenaire. Les commandes de tous les étudiants sont regroupées et envoyées au traiteur, qui cuisine en grande quantité : c'est ce qui permet des prix bas. Vous récupérez vos plats dans un point de collecte près de chez vous ou de votre école, ou vous vous les faites livrer.</p>"
     "<p>Cabas est un projet de fin d'études d'élèves ingénieurs de l'ECE Paris (2026-2027).</p>"),
    ("Comment ça marche ?", "comment-ca-marche",
     "Quatre étapes, cinq minutes par semaine.",
     "<ol><li><b>Créez votre profil</b> : régime, allergies, goûts, budget et nombre de repas par semaine.</li>"
     "<li><b>Choisissez vos plats</b> : le menu de la semaine est classé selon vos goûts, les plats qui ne vous conviennent pas sont écartés. Un bouton compose votre semaine en un clic, dans votre budget.</li>"
     "<li><b>Validez avant la date limite</b> : vous pouvez modifier ou annuler votre commande jusque-là.</li>"
     "<li><b>Récupérez vos plats</b> au point de collecte, gardez-les au réfrigérateur et notez-les : vos notes améliorent les recommandations.</li></ol>"),
    ("Questions fréquentes", "faq",
     "Les réponses aux questions que l'on nous pose le plus.",
     "<h3>Combien ça coûte ?</h3><p>Entre 3,50 € et 4,60 € le plat. Avec 10 repas Cabas et 4 déjeuners au Crous à 1 € par semaine, le total reste sous 200 € par mois.</p>"
     "<h3>Et si j'ai une allergie ?</h3><p>Déclarez-la dans votre profil : les plats qui contiennent cet allergène ne vous sont plus proposés et ne peuvent pas être commandés. Les 14 allergènes réglementaires sont indiqués sur chaque plat.</p>"
     "<h3>Combien de temps se conservent les plats ?</h3><p>Trois jours au réfrigérateur (0 à 4 °C). Le délai et le temps de réchauffage sont indiqués sur chaque plat.</p>"
     "<h3>Comment payer ?</h3><p>Dans cette première version, le paiement se fait à la remise des plats. Le paiement par carte en ligne arrive bientôt.</p>"
     "<h3>Je peux annuler ?</h3><p>Oui, jusqu'à la date limite de commande de la semaine.</p>"),
    ("Mentions légales", "mentions-legales",
     "Projet étudiant, version de démonstration.",
     "<p>Cabas est un projet de fin d'études. Cette version de démonstration ne vend aucun repas : les prestataires, points de collecte et comptes présents sont fictifs.</p>"
     "<p>Données personnelles : les informations de votre profil servent uniquement à vous proposer des plats adaptés et à préparer votre commande. Vous pouvez demander leur suppression à l'équipe.</p>"),
]


class Command(BaseCommand):
    help = "Crée les données de démonstration de Cabas (plats, menus, comptes, commandes, pages)."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Efface les données métier avant de recréer la démo.")
        parser.add_argument(
            "--password",
            default=os.getenv("CABAS_DEMO_PASSWORD", "cabas-demo-2026"),
            help="Mot de passe des comptes de démonstration.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        self.rng = random.Random(2026)
        if options["reset"]:
            self.reset()
        elif Provider.objects.filter(name=PROVIDER_NAME).exists():
            self.stdout.write(self.style.WARNING("Les données de démo existent déjà (utilisez --reset pour repartir de zéro)."))
            return

        allergens = {code: Allergen.objects.update_or_create(code=code, defaults={"name": name})[0] for code, name in ALLERGENS}
        tags = {slug: Tag.objects.update_or_create(slug=slug, defaults={"name": name, "kind": kind})[0] for slug, name, kind in TAGS}
        points = [self.create_point(*row) for row in POINTS]
        provider = Provider.objects.create(
            name=PROVIDER_NAME, contact_name="Léa Traiteur", email=f"contact@{DEMO_DOMAIN}", phone="01 23 45 67 89",
            address="Zone d'activités, 94200 Ivry-sur-Seine", notes="Prestataire fictif pour la démonstration.",
        )
        dishes = [self.create_dish(provider, allergens, tags, *row) for row in DISHES]

        password = options["password"]
        admin = self.create_user(f"admin@{DEMO_DOMAIN}", password, "Équipe", "Cabas", is_staff=True, is_superuser=True)
        provider_user = self.create_user(f"prestataire@{DEMO_DOMAIN}", password, "Léa", "Traiteur")
        provider.members.add(provider_user)
        student = self.create_user(f"etudiant@{DEMO_DOMAIN}", password, "Camille", "Martin")
        self.create_profile(student, school="ECE Paris", diet=Diet.NONE, liked=["epice", "riz", "asiatique", "poulet"],
                            point=points[0], tags=tags)
        synthetic = self.create_synthetic_students(points, tags, allergens)

        menus = self.create_menus(provider, dishes)
        past2, past1, current, _draft = menus
        self.fill_past_week(past2, synthetic[:18], [])
        self.fill_past_week(past1, synthetic[4:], [])
        # The demo student received these dishes (and rates some of them in create_ratings).
        self.create_order(student, past2, self.named_basket(past2, ["Curry de poulet, riz basmati", "Gratin de pâtes aux légumes",
                          "Nouilles sautées au poulet", "Chili sin carne, riz", "Dal de lentilles corail, riz"]), paid=True)
        self.create_order(student, past1, self.named_basket(past1, ["Curry de poulet, riz basmati", "Mafé de poulet, riz",
                          "Chili sin carne, riz", "Curry de pois chiches et épinards, semoule", "Brandade de cabillaud"]), paid=True)
        self.fill_current_week(current, synthetic[:8])
        self.create_ratings(synthetic, student, dishes)
        self.create_issue(past1)
        self.create_pages()

        self.stdout.write(self.style.SUCCESS("Données de démo créées."))
        self.stdout.write(
            f"  Administrateur : {admin.email}  ·  Prestataire : {provider_user.email}  ·  Étudiant : {student.email}\n"
            f"  Mot de passe des trois comptes : {password}\n"
            f"  Menu ouvert : {current} (commandes jusqu'au {timezone.localtime(current.order_deadline):%d/%m à %Hh%M})"
        )

    # --- helpers -----------------------------------------------------------------------------

    def reset(self):
        Issue.objects.all().delete()
        Rating.objects.all().delete()
        OrderLine.objects.all().delete()
        Order.objects.all().delete()
        MenuItem.objects.all().delete()
        WeeklyMenu.objects.all().delete()
        StudentProfile.objects.all().delete()
        Dish.objects.all().delete()
        Provider.objects.all().delete()
        CollectionPoint.objects.all().delete()
        User.objects.filter(email__endswith=f"@{DEMO_DOMAIN}").delete()
        User.objects.filter(email__endswith=f"@{SYNTHETIC_DOMAIN}").delete()
        ContentPage.objects.all().delete()
        self.stdout.write("Données métier effacées.")

    def create_point(self, name, address, postal_code, city, lat, lng, hours, instructions):
        return CollectionPoint.objects.create(
            name=name, address=address, postal_code=postal_code, city=city, latitude=Decimal(lat),
            longitude=Decimal(lng), opening_hours=hours, instructions=instructions,
        )

    def create_dish(self, provider, allergens, tags, name, description, price, grams, kcal, proteins, flags,
                    allergen_codes, tag_slugs, ingredients, reheating):
        dish = Dish.objects.create(
            provider=provider, name=name, description=description, price=Decimal(price), portion_grams=grams,
            calories_kcal=kcal, proteins_g=Decimal(proteins), ingredients=ingredients, reheating=reheating,
            is_vegetarian=V in flags or VG in flags, is_vegan=VG in flags, contains_pork=PORK in flags,
            is_halal=HALAL in flags, shelf_life_days=3,
        )
        dish.allergens.set([allergens[c] for c in allergen_codes])
        dish.tags.set([tags[t] for t in tag_slugs])
        return dish

    def create_user(self, email, password, first_name, last_name, **extra):
        user = User.objects.create_user(email=email, password=password, first_name=first_name,
                                        last_name=last_name, **extra)
        EmailAddress.objects.create(user=user, email=email, primary=True, verified=True)
        return user

    def create_profile(self, user, *, school, diet, liked, point, tags, allergen_list=(), budget="45.00",
                       meals=10, mode=DeliveryMode.PICKUP):
        profile = StudentProfile.objects.create(
            user=user, school=school, diet=diet, weekly_budget=Decimal(budget), meals_per_week=meals,
            delivery_mode=mode, collection_point=point if mode == DeliveryMode.PICKUP else None,
            address_line="12 rue de l'Exemple" if mode == DeliveryMode.HOME else "",
            postal_code="75011" if mode == DeliveryMode.HOME else "",
            city="Paris" if mode == DeliveryMode.HOME else "",
            onboarding_completed=True,
        )
        profile.liked_tags.set([tags[s] for s in liked])
        profile.allergens.set(list(allergen_list))
        return profile

    def create_synthetic_students(self, points, tags, allergens):
        rng = self.rng
        tag_slugs = list(tags)
        diets = [Diet.NONE] * 12 + [Diet.VEGETARIAN] * 4 + [Diet.HALAL] * 4 + [Diet.NO_PORK] * 2 + [Diet.VEGAN] * 2
        users = []
        for i in range(24):
            email = f"etudiant{i + 1:02d}@{SYNTHETIC_DOMAIN}"
            user = User.objects.create_user(email=email, password=None, first_name=FIRST_NAMES[i],
                                            last_name=rng.choice(LAST_NAMES))
            mode = DeliveryMode.HOME if i % 6 == 5 else DeliveryMode.PICKUP
            allergen_list = [allergens["arachides"]] if i == 3 else [allergens["gluten"]] if i == 9 else []
            self.create_profile(
                user, school=rng.choice(SCHOOLS), diet=diets[i], liked=rng.sample(tag_slugs, 3),
                point=points[i % len(points)], tags=tags, allergen_list=allergen_list,
                budget=str(rng.choice([35, 40, 45, 50])), meals=rng.choice([6, 8, 10, 10, 12]), mode=mode,
            )
            users.append(user)
        return users

    def create_menus(self, provider, dishes):
        now = timezone.localtime()
        deadline_day = (now + timedelta(days=3)).date()
        deadline = timezone.make_aware(datetime.combine(deadline_day, time(23, 59)))
        delivery = deadline_day + timedelta(days=2)
        week_start = delivery - timedelta(days=delivery.weekday())
        by_name = {d.name: d for d in dishes}
        plans = [
            (-14, WeeklyMenu.Status.ARCHIVED, ["Pâtes bolognaise", "Curry de poulet, riz basmati", "Chili sin carne, riz",
              "Gratin de pâtes aux légumes", "Poulet basquaise, riz", "Dal de lentilles corail, riz",
              "Nouilles sautées au poulet", "Tajine de légumes, semoule"], {}),
            (-7, WeeklyMenu.Status.ARCHIVED, ["Curry de pois chiches et épinards, semoule", "Mafé de poulet, riz",
              "Lasagnes ricotta-épinards", "Hachis parmentier", "Brandade de cabillaud", "Chili sin carne, riz",
              "Curry de poulet, riz basmati", "Petit salé aux lentilles"], {}),
            (0, WeeklyMenu.Status.PUBLISHED, ["Curry de poulet, riz basmati", "Pâtes bolognaise", "Chili sin carne, riz",
              "Gratin de pâtes aux légumes", "Curry de pois chiches et épinards, semoule", "Mafé de poulet, riz",
              "Dal de lentilles corail, riz", "Nouilles sautées au poulet", "Lasagnes ricotta-épinards",
              "Petit salé aux lentilles", "Brandade de cabillaud"], {"Mafé de poulet, riz": 40, "Brandade de cabillaud": 30}),
            (7, WeeklyMenu.Status.DRAFT, ["Poulet basquaise, riz", "Hachis parmentier", "Tajine de légumes, semoule",
              "Dal de lentilles corail, riz", "Nouilles sautées au poulet", "Gratin de pâtes aux légumes"], {}),
        ]
        menus = []
        for offset, status, names, caps in plans:
            menu = WeeklyMenu.objects.create(
                provider=provider,
                week_start=week_start + timedelta(days=offset),
                order_deadline=deadline + timedelta(days=offset),
                delivery_date=delivery + timedelta(days=offset),
                delivery_window="17h – 20h",
                status=status,
                notes="Menu de démonstration." if status == WeeklyMenu.Status.PUBLISHED else "",
            )
            for position, name in enumerate(names):
                MenuItem.objects.create(menu=menu, dish=by_name[name], sort_order=position, max_portions=caps.get(name))
            menus.append(menu)
        return menus

    def basket_for(self, user, menu):
        from catalogue.models import diet_allows

        profile = user.student_profile
        allergen_ids = set(profile.allergens.values_list("id", flat=True))
        liked = set(profile.liked_tags.values_list("slug", flat=True))
        items = [
            i for i in menu.items.select_related("dish").prefetch_related("dish__tags", "dish__allergens")
            if diet_allows(i.dish, profile.diet) and not allergen_ids & {a.id for a in i.dish.allergens.all()}
        ]
        items.sort(key=lambda i: -len(liked & {t.slug for t in i.dish.tags.all()}) - self.rng.random())
        meals = min(profile.meals_per_week, 10)
        chosen = items[: max(2, (meals + 1) // 2)]
        basket = {}
        for n in range(meals):
            item = chosen[n % len(chosen)]
            basket[item] = basket.get(item, 0) + 1
        return basket

    def named_basket(self, menu, names):
        items = {i.dish.name: i for i in menu.items.select_related("dish")}
        return {items[name]: 2 for name in names}

    def create_order(self, user, menu, basket, paid=False):
        profile = user.student_profile
        home = profile.delivery_mode == DeliveryMode.HOME
        order = Order.objects.create(
            student=user, menu=menu, delivery_mode=profile.delivery_mode,
            collection_point=None if home else profile.collection_point,
            delivery_address=profile.full_address if home else "",
            delivery_fee=menu.home_delivery_fee if home else Decimal("0"),
            payment_status=Order.PaymentStatus.PAID if paid else Order.PaymentStatus.PENDING,
        )
        for item, quantity in basket.items():
            OrderLine.objects.create(order=order, menu_item=item, dish=item.dish, dish_name=item.dish.name,
                                     unit_price=item.unit_price, quantity=quantity)
        order.recompute_total()
        return order

    def fill_past_week(self, menu, synthetic, students):
        for user in [*synthetic, *students]:
            self.create_order(user, menu, self.basket_for(user, menu), paid=True)

    def fill_current_week(self, menu, synthetic):
        for user in synthetic:
            self.create_order(user, menu, self.basket_for(user, menu))

    def create_ratings(self, synthetic, student, dishes):
        received = OrderLine.objects.filter(order__menu__delivery_date__lt=timezone.localdate()).values_list(
            "order__student_id", "dish_id"
        ).distinct()
        users = {u.id: u for u in synthetic}
        dish_by_id = {d.id: d for d in dishes}
        for user_id, dish_id in received:
            user = users.get(user_id)
            if user is None or self.rng.random() < 0.35:  # not everybody rates
                continue
            liked = set(user.student_profile.liked_tags.values_list("slug", flat=True))
            overlap = len(liked & set(dish_by_id[dish_id].tags.values_list("slug", flat=True)))
            stars = max(1, min(5, 3 + overlap + self.rng.choice([-1, 0, 0, 1])))
            Rating.objects.create(student=user, dish_id=dish_id, stars=stars)
        # The demo student rated part of what they received two weeks ago.
        by_name = {d.name: d for d in dishes}
        for name, stars, comment in [
            ("Curry de poulet, riz basmati", 5, "Très bon, bien épicé."),
            ("Gratin de pâtes aux légumes", 2, "Un peu fade."),
            ("Nouilles sautées au poulet", 4, ""),
        ]:
            Rating.objects.create(student=student, dish=by_name[name], stars=stars, comment=comment)

    def create_issue(self, menu):
        order = Order.objects.filter(menu=menu, student__email__endswith=f"@{SYNTHETIC_DOMAIN}").first()
        if order:
            Issue.objects.create(order=order, category=Issue.Category.MISSING,
                                 message="Il manquait une portion de lasagnes dans mon sac.")

    def create_pages(self):
        site = Site.objects.filter(is_default_site=True).first()
        parent = site.root_page if site else Page.objects.get(depth=1)
        if parent.title.startswith("Welcome"):
            parent.title = "Contenus Cabas"
            parent.save()
        for title, slug, intro, body in PAGES:
            page = ContentPage(title=title, slug=slug, intro=intro, body=body)
            parent.add_child(instance=page)
            page.save_revision().publish()
