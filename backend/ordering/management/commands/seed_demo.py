"""Demo data for Cabas: allergens, tastes, ingredients with their prices, one caterer,
16 dishes with their recipe (7 meat, 3 fish, 6 vegetarian; price paid to the caterer computed
from the ingredients, students pay the fixed price of the price scale), 4 points relais,
3 demo accounts (student, caterer, administrator), paid orders in dishes of 5 portions, ratings
and the editorial pages.

6 weekly menus of 8 to 10 recipes, 7 days apart, all with the rule "orders close 7 days before
the first pickup day" (see MENU_PLANS). No threshold (min_dishes = 0): every menu is cooked.
  - 3 past menus, picked up and rated;
  - 1 confirmed menu, picked up in the next days: the caterer can mark dishes ready / handed over;
  - 1 open menu with 3 pickup days: the student can order;
  - 1 draft, filled by the rotation rule (2 meat, 2 fish, 4 vegetarian not offered lately).
The confirmed menus are produced by the real rules (services.close_menu), the payments by
services.pay_order_demo.

The ingredient prices are ESTIMATES of professional (Metro) prices, to replace with real
price checks (back-office > Catalogue > Ingrédients, or `manage.py import_ingredients`).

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
from catalogue.models import Allergen, Diet, Dish, DishIngredient, Ingredient, PricingSettings, Provider, Tag
from cms.models import ContentPage
from ordering.models import (
    ORDER_LEAD_DAYS,
    CollectionPoint,
    DeliveryMode,
    Issue,
    MenuItem,
    Order,
    OrderLine,
    Rating,
    WeeklyMenu,
)
from ordering.services import close_menu, pay_order_demo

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

# name, description, grams, kcal, proteins, diet, allergens, tags, ingredients, reheating
V, VG, PORK, HALAL = "vegetarian", "vegan", "pork", "halal"
DISHES = [
    ("Pâtes bolognaise", "Sauce tomate mijotée au bœuf haché, carottes et céleri.", 400, 640, 31,
     {HALAL}, ["gluten", "celeri"], ["pates", "boeuf", "italienne", "reconfortant"],
     "Pâtes de blé, bœuf haché, tomates, carottes, céleri, oignons, huile d'olive.", "3 min au micro-ondes, couvert"),
    ("Curry de poulet, riz basmati", "Poulet mariné au yaourt et aux épices douces.", 400, 610, 34,
     {HALAL}, ["lait"], ["riz", "poulet", "indienne", "epice"],
     "Poulet, riz basmati, yaourt, tomates, oignons, garam masala, gingembre.", "2 min 30 au micro-ondes"),
    ("Chili sin carne, riz", "Haricots rouges, maïs et poivrons relevés au cumin.", 400, 540, 18,
     {VG, HALAL}, [], ["riz", "legumineuses", "mexicaine", "epice", "legumes"],
     "Haricots rouges, maïs, poivrons, tomates, riz, cumin, paprika.", "2 min 30 au micro-ondes"),
    ("Gratin de pâtes aux légumes", "Penne, courgettes et poivrons, béchamel gratinée.", 380, 620, 22,
     {V, HALAL}, ["gluten", "lait"], ["pates", "fromage", "reconfortant", "legumes"],
     "Penne, courgettes, poivrons, béchamel, emmental.", "3 min au micro-ondes ou 10 min au four"),
    ("Curry de pois chiches et épinards, semoule", "Pois chiches et épinards au lait de coco.", 400, 560, 19,
     {VG, HALAL}, ["gluten"], ["semoule", "legumineuses", "indienne", "epice", "legumes"],
     "Pois chiches, épinards, lait de coco, tomates, semoule de blé, curry.", "2 min 30 au micro-ondes"),
    ("Poulet basquaise, riz", "Poulet mijoté aux poivrons et piment d'Espelette.", 400, 580, 33,
     {HALAL}, [], ["riz", "poulet", "francaise", "legumes"],
     "Poulet, poivrons, tomates, oignons, riz, piment d'Espelette.", "2 min 30 au micro-ondes"),
    ("Brandade de cabillaud", "Purée de pommes de terre et cabillaud, salade verte.", 380, 520, 26,
     {HALAL}, ["poisson", "lait"], ["pomme-de-terre", "poisson", "francaise", "reconfortant"],
     "Cabillaud, pommes de terre, lait, ail, huile d'olive.", "3 min au micro-ondes"),
    ("Dal de lentilles corail, riz", "Lentilles corail au curcuma, tomates et coriandre.", 400, 530, 21,
     {VG, HALAL}, ["moutarde"], ["riz", "legumineuses", "indienne", "epice"],
     "Lentilles corail, riz, tomates, curcuma, graines de moutarde, coriandre.", "2 min 30 au micro-ondes"),
    ("Mafé de poulet, riz", "Poulet à la sauce cacahuète, patate douce et carotte.", 400, 690, 35,
     {HALAL}, ["arachides"], ["riz", "poulet", "africaine", "reconfortant"],
     "Poulet, pâte d'arachide, patate douce, carottes, tomates, riz.", "3 min au micro-ondes"),
    ("Lasagnes ricotta-épinards", "Lasagnes végétariennes, ricotta et épinards.", 380, 600, 24,
     {V, HALAL}, ["gluten", "lait", "oeufs"], ["pates", "fromage", "italienne", "legumes"],
     "Pâtes aux œufs, ricotta, épinards, sauce tomate, mozzarella.", "3 min au micro-ondes ou 15 min au four"),
    ("Nouilles sautées au poulet", "Nouilles de blé, poulet, chou et carottes, sauce soja.", 380, 590, 30,
     {HALAL}, ["gluten", "soja", "sesame"], ["pates", "poulet", "asiatique", "legumes"],
     "Nouilles de blé, poulet, chou, carottes, sauce soja, huile de sésame.", "2 min au micro-ondes"),
    ("Hachis parmentier", "Bœuf effiloché et purée maison gratinée.", 400, 620, 30,
     {HALAL}, ["lait"], ["pomme-de-terre", "boeuf", "francaise", "reconfortant"],
     "Bœuf, pommes de terre, lait, beurre, oignons.", "3 min au micro-ondes"),
    ("Tajine de légumes, semoule", "Carottes, courgettes, pois chiches et raisins secs.", 400, 510, 15,
     {VG, HALAL}, ["gluten", "sulfites"], ["semoule", "legumes", "orientale", "leger", "legumineuses"],
     "Carottes, courgettes, pois chiches, raisins secs, semoule de blé, ras-el-hanout.", "2 min 30 au micro-ondes"),
    ("Petit salé aux lentilles", "Lentilles vertes mijotées, palette et saucisse fumée.", 400, 650, 34,
     {PORK}, ["sulfites", "celeri"], ["legumineuses", "francaise", "reconfortant"],
     "Lentilles vertes, palette de porc, saucisse fumée, carottes, oignons.", "3 min au micro-ondes"),
    ("Pâtes au thon et à la tomate", "Penne, thon et sauce tomate aux olives et câpres.", 400, 590, 30,
     {HALAL}, ["gluten", "poisson"], ["pates", "poisson", "italienne"],
     "Penne, thon, tomates, oignons, olives, câpres, huile d'olive.", "3 min au micro-ondes"),
    ("Colin à la crème, riz et carottes", "Filet de colin, sauce crème citronnée, riz et carottes.", 400, 540, 28,
     {HALAL}, ["poisson", "lait"], ["riz", "poisson", "francaise", "leger"],
     "Colin d'Alaska, crème fraîche, riz, carottes, citron, aneth.", "2 min 30 au micro-ondes"),
]

# Ingredients as the caterer buys them: name, pack, quantity, unit, price HT (€), keeps after opening.
# ESTIMATED professional prices (Metro order of magnitude, end of 2026): to check in store.
G, ML, PORTION = "g", "ml", "portion"
INGREDIENTS = [
    ("Riz basmati", "sac 5 kg", 5000, G, "9.50", True),
    ("Pâtes penne", "sac 5 kg", 5000, G, "7.50", True),
    ("Semoule de blé", "sac 5 kg", 5000, G, "8.00", True),
    ("Nouilles de blé", "carton 3 kg", 3000, G, "9.00", True),
    ("Feuilles de lasagnes", "carton 3 kg", 3000, G, "9.50", True),
    ("Pommes de terre", "sac 10 kg", 10000, G, "8.00", True),
    ("Hauts de cuisse de poulet", "barquette 5 kg", 5000, G, "32.50", False),
    ("Bœuf haché 15 %", "barquette 5 kg", 5000, G, "42.50", False),
    ("Bœuf à braiser", "barquette 2,5 kg", 2500, G, "27.50", False),
    ("Cabillaud surgelé", "carton 5 kg", 5000, G, "55.00", True),
    ("Palette de porc et saucisse fumée", "lot 2 kg", 2000, G, "17.00", False),
    ("Lentilles corail", "sac 5 kg", 5000, G, "11.00", True),
    ("Lentilles vertes", "sac 5 kg", 5000, G, "10.00", True),
    ("Pois chiches secs", "sac 5 kg", 5000, G, "9.50", True),
    ("Haricots rouges", "boîte 3/1 (1,6 kg égouttés)", 1600, G, "2.80", False),
    ("Maïs doux", "boîte 3/1 (1,9 kg égouttés)", 1900, G, "4.20", False),
    ("Tomates concassées", "boîte 5/1 (4 kg)", 4000, G, "4.90", False),
    ("Oignons", "sac 10 kg", 10000, G, "9.00", True),
    ("Carottes", "sac 10 kg", 10000, G, "8.50", True),
    ("Courgettes", "colis 5 kg", 5000, G, "9.00", True),
    ("Poivrons surgelés", "sac 2,5 kg", 2500, G, "5.50", True),
    ("Épinards surgelés", "sac 2,5 kg", 2500, G, "5.00", True),
    ("Patates douces", "colis 5 kg", 5000, G, "9.50", True),
    ("Chou blanc", "pièce de 2 kg", 2000, G, "2.20", True),
    ("Ail", "filet 1 kg", 1000, G, "6.00", True),
    ("Raisins secs", "sachet 1 kg", 1000, G, "5.00", True),
    ("Lait de coco", "brique 1 L", 1000, ML, "2.60", False),
    ("Yaourt nature", "seau 1 kg", 1000, G, "1.60", False),
    ("Béchamel", "brique 1 L", 1000, ML, "2.10", False),
    ("Lait demi-écrémé", "brique 1 L", 1000, ML, "0.95", False),
    ("Emmental râpé", "sachet 1 kg", 1000, G, "7.90", False),
    ("Ricotta", "seau 1,5 kg", 1500, G, "7.50", False),
    ("Mozzarella", "sachet 1 kg", 1000, G, "7.00", False),
    ("Beurre doux", "plaque 1 kg", 1000, G, "8.50", True),
    ("Pâte d'arachide", "pot 1 kg", 1000, G, "5.50", True),
    ("Sauce soja", "bouteille 1 L", 1000, ML, "3.50", True),
    ("Huile d'olive", "bidon 5 L", 5000, ML, "32.00", True),
    ("Huile de tournesol", "bidon 5 L", 5000, ML, "9.50", True),
    ("Thon au naturel", "boîte 1,7 kg (1,4 kg égoutté)", 1400, G, "16.50", False),
    ("Colin d'Alaska surgelé", "carton 5 kg (filets)", 5000, G, "38.00", True),
    ("Crème fraîche épaisse", "seau 1 L", 1000, ML, "3.90", False),
    ("Épices et aromates", "forfait par portion", 100, PORTION, "5.00", True),
]

# Recipe of each dish, quantities for ONE portion (in the unit of the ingredient).
RECIPES = {
    "Pâtes bolognaise": [("Pâtes penne", 110), ("Bœuf haché 15 %", 100), ("Tomates concassées", 120),
                         ("Carottes", 40), ("Oignons", 30), ("Ail", 3), ("Huile d'olive", 8), ("Épices et aromates", 1)],
    "Curry de poulet, riz basmati": [("Riz basmati", 90), ("Hauts de cuisse de poulet", 130), ("Yaourt nature", 40),
                                     ("Tomates concassées", 80), ("Oignons", 40), ("Huile de tournesol", 8),
                                     ("Épices et aromates", 1)],
    "Chili sin carne, riz": [("Riz basmati", 90), ("Haricots rouges", 150), ("Maïs doux", 50), ("Poivrons surgelés", 60),
                             ("Tomates concassées", 100), ("Oignons", 30), ("Huile de tournesol", 8),
                             ("Épices et aromates", 1)],
    "Gratin de pâtes aux légumes": [("Pâtes penne", 110), ("Courgettes", 80), ("Poivrons surgelés", 50),
                                    ("Béchamel", 100), ("Emmental râpé", 30), ("Huile d'olive", 5)],
    "Curry de pois chiches et épinards, semoule": [("Pois chiches secs", 70), ("Épinards surgelés", 100),
                                                   ("Lait de coco", 80), ("Tomates concassées", 80),
                                                   ("Semoule de blé", 80), ("Oignons", 30), ("Épices et aromates", 1)],
    "Poulet basquaise, riz": [("Hauts de cuisse de poulet", 130), ("Poivrons surgelés", 100), ("Tomates concassées", 100),
                              ("Oignons", 40), ("Riz basmati", 90), ("Huile d'olive", 8), ("Épices et aromates", 1)],
    "Brandade de cabillaud": [("Cabillaud surgelé", 100), ("Pommes de terre", 220), ("Lait demi-écrémé", 60),
                              ("Ail", 3), ("Huile d'olive", 10)],
    "Dal de lentilles corail, riz": [("Lentilles corail", 90), ("Riz basmati", 90), ("Tomates concassées", 80),
                                     ("Oignons", 30), ("Huile de tournesol", 8), ("Épices et aromates", 1)],
    "Mafé de poulet, riz": [("Hauts de cuisse de poulet", 120), ("Pâte d'arachide", 30), ("Patates douces", 80),
                            ("Carottes", 50), ("Tomates concassées", 60), ("Riz basmati", 90), ("Oignons", 30),
                            ("Épices et aromates", 1)],
    "Lasagnes ricotta-épinards": [("Feuilles de lasagnes", 90), ("Ricotta", 80), ("Épinards surgelés", 100),
                                  ("Tomates concassées", 100), ("Mozzarella", 30), ("Huile d'olive", 5)],
    "Nouilles sautées au poulet": [("Nouilles de blé", 100), ("Hauts de cuisse de poulet", 110), ("Chou blanc", 80),
                                   ("Carottes", 50), ("Sauce soja", 15), ("Huile de tournesol", 10)],
    "Hachis parmentier": [("Bœuf à braiser", 110), ("Pommes de terre", 220), ("Lait demi-écrémé", 50),
                          ("Beurre doux", 10), ("Oignons", 40)],
    "Tajine de légumes, semoule": [("Carottes", 80), ("Courgettes", 80), ("Pois chiches secs", 50), ("Raisins secs", 15),
                                   ("Semoule de blé", 90), ("Oignons", 30), ("Huile d'olive", 8),
                                   ("Épices et aromates", 1)],
    "Petit salé aux lentilles": [("Lentilles vertes", 90), ("Palette de porc et saucisse fumée", 120), ("Carottes", 50),
                                 ("Oignons", 30)],
    "Pâtes au thon et à la tomate": [("Pâtes penne", 110), ("Thon au naturel", 80), ("Tomates concassées", 120),
                                     ("Oignons", 30), ("Huile d'olive", 8), ("Épices et aromates", 1)],
    "Colin à la crème, riz et carottes": [("Colin d'Alaska surgelé", 120), ("Crème fraîche épaisse", 40),
                                          ("Riz basmati", 90), ("Carottes", 80), ("Épices et aromates", 1)],
}

# Points relais: name, kind, address, postal code, city, lat, lng, hours, instructions, fridge
CROUS, HOUSE, SCHOOL = "crous", "student_house", "school"
POINTS = [
    ("Résidence Crous Grenelle (démo)", CROUS, "Quai de Grenelle", "75015", "Paris", "48.851600", "2.286500",
     "Jours de retrait, 18h – 20h", "Loge de la résidence : donnez votre code de retrait.", True),
    ("Maison des étudiants Paris 13 (démo)", HOUSE, "Avenue de France", "75013", "Paris", "48.830300", "2.377000",
     "Jours de retrait, 17h – 20h", "Frigo Cabas au rez-de-chaussée, à côté de la cafétéria.", True),
    ("Résidence Crous Jourdan (démo)", CROUS, "Boulevard Jourdan", "75014", "Paris", "48.819500", "2.337800",
     "Jours de retrait, 18h – 21h", "Accueil de la résidence.", False),
    ("Maison de l'étudiant Saint-Denis (démo)", HOUSE, "Rue de la Liberté", "93200", "Saint-Denis", "48.944900",
     "2.363700", "Jours de retrait, 12h – 14h", "Local de l'association étudiante, bâtiment A.", True),
]

# The 6 menus of the demo: key, first pickup day (days from today), other pickup days (days after
# the first), dishes of the week (8 to 10, at least 4 vegetarian). The draft is left empty: it is
# filled by the rotation rule (WeeklyMenu.rotation_dishes), like a menu saved empty in the back-office.
MENU_PLANS = [
    ("past3", -18, [3], ["Curry de poulet, riz basmati", "Pâtes bolognaise", "Brandade de cabillaud",
                         "Pâtes au thon et à la tomate", "Chili sin carne, riz", "Dal de lentilles corail, riz",
                         "Tajine de légumes, semoule", "Gratin de pâtes aux légumes"]),
    ("past2", -11, [3], ["Hachis parmentier", "Nouilles sautées au poulet", "Colin à la crème, riz et carottes",
                         "Brandade de cabillaud", "Dal de lentilles corail, riz", "Chili sin carne, riz",
                         "Lasagnes ricotta-épinards", "Curry de pois chiches et épinards, semoule"]),
    ("past1", -4, [3], ["Mafé de poulet, riz", "Petit salé aux lentilles", "Colin à la crème, riz et carottes",
                        "Pâtes au thon et à la tomate", "Curry de pois chiches et épinards, semoule",
                        "Lasagnes ricotta-épinards", "Tajine de légumes, semoule", "Gratin de pâtes aux légumes"]),
    ("confirmed", 3, [3], ["Poulet basquaise, riz", "Pâtes bolognaise", "Brandade de cabillaud",
                           "Colin à la crème, riz et carottes", "Lasagnes ricotta-épinards", "Chili sin carne, riz",
                           "Dal de lentilles corail, riz", "Tajine de légumes, semoule",
                           "Curry de pois chiches et épinards, semoule"]),
    ("open", 10, [2, 4], ["Curry de poulet, riz basmati", "Hachis parmentier", "Nouilles sautées au poulet",
                          "Pâtes au thon et à la tomate", "Colin à la crème, riz et carottes",
                          "Gratin de pâtes aux légumes", "Dal de lentilles corail, riz",
                          "Curry de pois chiches et épinards, semoule", "Chili sin carne, riz",
                          "Lasagnes ricotta-épinards"]),
    ("draft", 17, [3], []),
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
     "<p>Chaque semaine, un traiteur partenaire propose 8 à 10 plats (viande, poisson, végétarien), qui changent d'une semaine à l'autre. Vous choisissez jusqu'à trois plats de 5 portions, soit 5, 10 ou 15 repas, au même prix fixe. Les commandes de tous les étudiants sont regroupées et le traiteur cuisine en grande quantité : c'est ce qui permet des prix bas. Il dépose les plats dans un point relais (résidence Crous, maison étudiante), où vous les récupérez.</p>"
     "<p>Cabas est un projet de fin d'études d'élèves ingénieurs de l'ECE Paris (2026-2027).</p>"),
    ("Comment ça marche ?", "comment-ca-marche",
     "Quatre étapes, cinq minutes par semaine.",
     "<ol><li><b>Créez votre profil</b> : régime, allergies, goûts et point relais.</li>"
     "<li><b>Choisissez vos plats</b> : 3 plats maximum de 5 portions, au même prix fixe, classés selon vos goûts. Ceux qui ne conviennent pas à votre régime ou à vos allergies sont écartés. Vous choisissez un jour de retrait pour chaque plat.</li>"
     "<li><b>Payez avant la date limite</b>, 7 jours avant le premier retrait. Vous pouvez annuler jusque-là : vous êtes remboursé.</li>"
     "<li><b>Récupérez vos plats</b> au point relais avec votre code de retrait, le jour choisi. Un plat se conserve 3 jours au réfrigérateur. Notez-les : vos notes améliorent les recommandations.</li></ol>"),
    ("Questions fréquentes", "faq",
     "Les réponses aux questions que l'on nous pose le plus.",
     "<h3>Combien ça coûte ?</h3><p>Tous les plats ont le même prix fixe, affiché sur la page de la semaine (15 € le plat de 5 portions dans cette démonstration, soit 3 € le repas). Le coût réel varie d'un plat à l'autre selon ses ingrédients : Cabas paie la différence au traiteur.</p>"
     "<h3>Et si j'ai une allergie ?</h3><p>Déclarez-la dans votre profil : les plats qui contiennent cet allergène ne vous sont plus proposés et ne peuvent pas être commandés. Les 14 allergènes réglementaires sont indiqués sur chaque plat.</p>"
     "<h3>Combien de temps se conservent les plats ?</h3><p>Trois jours au réfrigérateur (0 à 4 °C). C'est pourquoi le traiteur propose 2 ou 3 jours de retrait : vous choisissez le jour de chaque plat.</p>"
     "<h3>Comment payer ?</h3><p>Par carte, au moment de commander. Cette version est une démonstration : le paiement est simulé, aucune somme n'est débitée et aucun numéro de carte n'est enregistré.</p>"
     "<h3>Je peux annuler ?</h3><p>Oui, jusqu'à la date limite de commande : la commande est remboursée. Une commande payée ne se modifie pas : annulez-la puis recommandez.</p>"
     "<h3>Et si peu d'étudiants commandent ?</h3><p>Votre commande est préparée quand même : il n'y a pas de minimum de commandes.</p>"),
    ("Mentions légales", "mentions-legales",
     "Projet étudiant, version de démonstration.",
     "<p>Cabas est un projet de fin d'études. Cette version de démonstration ne vend aucun repas : les traiteurs, points relais, prix et comptes présents sont fictifs.</p>"
     "<p>Données personnelles : les informations de votre profil servent uniquement à vous proposer des plats adaptés et à préparer votre commande. Vous pouvez demander leur suppression à l'équipe.</p>"),
]


class Command(BaseCommand):
    help = "Crée les données de démonstration de Cabas (ingrédients, plats, menus, comptes, commandes, pages)."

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
        PricingSettings.load()  # price scale of the economic model v5 (20 €/h, 3 min per portion...)
        ingredients = {row[0]: self.create_ingredient(*row) for row in INGREDIENTS}
        points = [self.create_point(*row) for row in POINTS]
        provider = Provider.objects.create(
            name=PROVIDER_NAME, contact_name="Léa Traiteur", email=f"contact@{DEMO_DOMAIN}", phone="01 23 45 67 89",
            address="Zone d'activités, 94200 Ivry-sur-Seine", notes="Traiteur fictif pour la démonstration.",
        )
        dishes = [self.create_dish(provider, allergens, tags, ingredients, *row) for row in DISHES]

        password = options["password"]
        admin = self.create_user(f"admin@{DEMO_DOMAIN}", password, "Équipe", "Cabas", is_staff=True, is_superuser=True)
        provider_user = self.create_user(f"prestataire@{DEMO_DOMAIN}", password, "Léa", "Traiteur")
        provider.members.add(provider_user)
        student = self.create_user(f"etudiant@{DEMO_DOMAIN}", password, "Camille", "Martin")
        self.create_profile(student, school="ECE Paris", diet=Diet.NONE, liked=["epice", "riz", "asiatique", "poulet"],
                            point=points[0], tags=tags)
        synthetic = self.create_synthetic_students(points, tags, allergens)

        menus = self.create_menus(provider, dishes, points)
        past3, past2, past1 = menus["past3"], menus["past2"], menus["past1"]
        confirmed, current = menus["confirmed"], menus["open"]

        def demo_order(menu, first, second=None):
            """Order of the demo student: one dish per pickup day."""
            items = {item.dish.name: item for item in menu.items.select_related("dish")}
            lines = [(items[first], 1, 1)] + ([(items[second], 1, 2)] if second else [])
            return self.create_order(student, menu, lines)

        # Three past weeks: dishes handed over (the demo student rates some below). No threshold:
        # even the small week (2 orders) is cooked, Cabas pays the difference to the caterer.
        self.fill_week(past3, synthetic[:18])
        demo_order(past3, "Curry de poulet, riz basmati", "Chili sin carne, riz")
        self.deliver(past3)
        demo_order(past2, "Dal de lentilles corail, riz")
        self.fill_week(past2, synthetic[:1])
        self.deliver(past2)
        self.fill_week(past1, synthetic[4:])
        demo_order(past1, "Mafé de poulet, riz", "Curry de pois chiches et épinards, semoule")
        self.deliver(past1)

        # The week being prepared: the caterer has dishes to mark ready / handed over.
        self.fill_week(confirmed, synthetic[2:14])
        demo_order(confirmed, "Poulet basquaise, riz", "Lasagnes ricotta-épinards")
        close_menu(confirmed)

        # The open week: other students already ordered, the demo student has not yet.
        self.fill_week(current, synthetic[:8])

        self.create_ratings(synthetic, student, dishes)
        self.create_issue(past1)
        self.create_pages()

        prices = sorted(d.price for d in dishes)
        student_price = PricingSettings.student_price()
        self.stdout.write(self.style.SUCCESS("Données de démo créées."))
        self.stdout.write(
            f"  Administrateur : {admin.email}  ·  Prestataire : {provider_user.email}  ·  Étudiant : {student.email}\n"
            f"  Mot de passe des trois comptes : {password}\n"
            f"  Menu ouvert : {current} (commandes jusqu'au {timezone.localtime(current.order_deadline):%d/%m à %Hh%M}, "
            f"premier retrait le {current.delivery_date:%d/%m}, {current.dishes_ordered()} plats commandés, "
            f"{current.items.count()} plats au choix)\n"
            f"  Menu confirmé, à préparer : {confirmed} (retraits à partir du {confirmed.delivery_date:%d/%m})\n"
            f"  Prix fixe pour l'étudiant : {student_price} € le plat de 5 portions\n"
            f"  Prix payés au traiteur, calculés depuis les ingrédients : de {prices[0]} € à {prices[-1]} €"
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
        DishIngredient.objects.all().delete()
        Dish.objects.all().delete()
        Ingredient.objects.all().delete()
        PricingSettings.objects.all().delete()
        Provider.objects.all().delete()
        CollectionPoint.objects.all().delete()
        User.objects.filter(email__endswith=f"@{DEMO_DOMAIN}").delete()
        User.objects.filter(email__endswith=f"@{SYNTHETIC_DOMAIN}").delete()
        ContentPage.objects.all().delete()
        self.stdout.write("Données métier effacées.")

    def create_ingredient(self, name, pack_label, quantity, unit, price_ht, keeps):
        return Ingredient.objects.create(
            name=name, pack_label=pack_label, pack_quantity=Decimal(quantity), unit=unit,
            pack_price_ht=Decimal(price_ht), keeps_after_opening=keeps,
            price_source="",  # empty = estimate, to replace by a real price check
        )

    def create_point(self, name, kind, address, postal_code, city, lat, lng, hours, instructions, fridge):
        return CollectionPoint.objects.create(
            name=name, kind=kind, address=address, postal_code=postal_code, city=city, latitude=Decimal(lat),
            longitude=Decimal(lng), opening_hours=hours, instructions=instructions, has_fridge=fridge,
        )

    def create_dish(self, provider, allergens, tags, ingredients, name, description, grams, kcal, proteins, flags,
                    allergen_codes, tag_slugs, ingredients_text, reheating):
        dish = Dish.objects.create(
            provider=provider, name=name, description=description, price=Decimal("15.00"), portion_grams=grams,
            category=Dish.Category.FISH if "poisson" in tag_slugs else Dish.Category.MEAT,
            calories_kcal=kcal, proteins_g=Decimal(proteins), ingredients=ingredients_text, reheating=reheating,
            is_vegetarian=V in flags or VG in flags, is_vegan=VG in flags, contains_pork=PORK in flags,
            is_halal=HALAL in flags, shelf_life_days=3,
        )
        dish.allergens.set([allergens[c] for c in allergen_codes])
        dish.tags.set([tags[t] for t in tag_slugs])
        for ingredient_name, quantity in RECIPES[name]:
            DishIngredient.objects.create(
                dish=dish, ingredient=ingredients[ingredient_name], quantity_per_portion=Decimal(quantity)
            )
        dish.refresh_costs()
        # Price paid to the caterer = price computed from the recipe (the team may round it in the back-office).
        # The student pays the fixed price of the price scale, the same for every dish.
        dish.price = dish.computed_price
        Dish.objects.filter(pk=dish.pk).update(price=dish.price)
        return dish

    def create_user(self, email, password, first_name, last_name, **extra):
        user = User.objects.create_user(email=email, password=password, first_name=first_name,
                                        last_name=last_name, **extra)
        EmailAddress.objects.create(user=user, email=email, primary=True, verified=True)
        return user

    def create_profile(self, user, *, school, diet, liked, point, tags, allergen_list=(), budget="45.00", dishes=2):
        profile = StudentProfile.objects.create(
            user=user, school=school, diet=diet, weekly_budget=Decimal(budget), dishes_per_week=dishes,
            delivery_mode=DeliveryMode.PICKUP, collection_point=point, onboarding_completed=True,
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
            allergen_list = [allergens["arachides"]] if i == 3 else [allergens["gluten"]] if i == 9 else []
            self.create_profile(
                user, school=rng.choice(SCHOOLS), diet=diets[i], liked=rng.sample(tag_slugs, 3),
                point=points[i % len(points)], tags=tags, allergen_list=allergen_list,
                budget=str(rng.choice([25, 35, 40, 45, 50])), dishes=rng.choice([1, 2, 2, 3]),
            )
            users.append(user)
        return users

    def create_menus(self, provider, dishes, points):
        """The 6 menus of MENU_PLANS, by key. Each one is created published (the draft apart)
        and follows the rules of the back-office: orders close ORDER_LEAD_DAYS (7) days before
        the first pickup day, 2 or 3 pickup days, the week starts on the Monday of the first one.
        handle() then closes the past ones with the real rules."""
        today = timezone.localdate()
        by_name = {d.name: d for d in dishes}
        menus = {}
        for key, first_in_days, next_days, plan_dishes in MENU_PLANS:
            first = today + timedelta(days=first_in_days)
            others = [first + timedelta(days=n) for n in next_days]
            deadline_day = first - timedelta(days=ORDER_LEAD_DAYS)
            menu = WeeklyMenu.objects.create(
                provider=provider,
                week_start=first - timedelta(days=first.weekday()),
                order_deadline=timezone.make_aware(datetime.combine(deadline_day, time(23, 59))),
                delivery_date=first,
                delivery_window="18h – 20h",
                second_delivery_date=others[0],
                second_delivery_window="18h – 20h",
                third_delivery_date=others[1] if len(others) > 1 else None,
                third_delivery_window="12h – 14h",
                status=WeeklyMenu.Status.DRAFT if key == "draft" else WeeklyMenu.Status.PUBLISHED,
                notes="Menu de démonstration." if key == "open" else "",
            )
            menu.collection_points.set(points)
            menu.save()
            for position, name in enumerate(plan_dishes):
                MenuItem.objects.create(menu=menu, dish=by_name[name], sort_order=position)
            if not plan_dishes:
                menu.fill_with_catalogue()  # rotation: 2 meat, 2 fish, 4 vegetarian not offered lately
            if key != "draft":
                assert menu.menu_problems() == [], menu.menu_problems()  # the demo follows the back-office rules
            menus[key] = menu
        return menus

    def basket_for(self, user, menu):
        """The dishes a synthetic student would take: (menu item, dishes, pickup day) lines,
        within their budget, one dish per pickup day."""
        from catalogue.models import diet_allows

        profile = user.student_profile
        allergen_ids = set(profile.allergens.values_list("id", flat=True))
        items = [
            i for i in menu.items.select_related("dish").prefetch_related("dish__allergens")
            if diet_allows(i.dish, profile.diet) and not allergen_ids & {a.id for a in i.dish.allergens.all()}
            and (i.max_dishes is None or i.remaining_dishes() > 0)
        ]
        self.rng.shuffle(items)
        slots = [slot["number"] for slot in menu.slots]
        self.rng.shuffle(slots)
        days = sorted(slots[n % len(slots)] for n in range(profile.dishes_per_week))
        lines, budget = [], profile.weekly_budget
        for index, day in enumerate(days):
            affordable = [i for i in items if i.unit_price <= budget]
            if not affordable:
                break
            item = affordable[index % len(affordable)]
            lines.append((item, 1, day))
            budget -= item.unit_price
        return lines

    def create_order(self, user, menu, lines):
        """A paid order. The demo payment gives it its reference and its pickup code; it is
        dated a few days before the deadline of its menu (or a few hours ago for the open menu)."""
        profile = user.student_profile
        order = Order.objects.create(
            student=user, menu=menu, delivery_mode=DeliveryMode.PICKUP, collection_point=profile.collection_point,
        )
        for item, quantity, slot in lines:
            OrderLine.objects.create(order=order, menu_item=item, dish=item.dish, dish_name=item.dish.name,
                                     unit_price=item.unit_price, quantity=quantity, slot=slot)
        order.recompute_total()
        pay_order_demo(order)
        latest = min(menu.order_deadline, timezone.now())
        when = latest - timedelta(hours=self.rng.randint(2, 96))
        Order.objects.filter(pk=order.pk).update(created_at=when, paid_at=when)
        return order

    def fill_week(self, menu, synthetic):
        for user in synthetic:
            lines = self.basket_for(user, menu)
            if lines:
                self.create_order(user, menu, lines)

    def deliver(self, menu):
        """A past week: threshold reached (real rule), every dish made ready then handed over
        on its pickup day, and the menu archived."""
        status = close_menu(menu)
        assert status == WeeklyMenu.Status.SENT, f"{menu} : seuil non atteint dans la démo"
        for slot in menu.slots:
            ready = timezone.make_aware(datetime.combine(slot["date"], time(16, 0)))
            OrderLine.objects.filter(order__menu=menu, order__status=Order.Status.CONFIRMED, slot=slot["number"]).update(
                ready_at=ready, picked_up_at=ready + timedelta(hours=2, minutes=self.rng.randint(5, 55))
            )
        menu.status = WeeklyMenu.Status.ARCHIVED
        menu.save(update_fields=["status", "updated_at"])

    def create_ratings(self, synthetic, student, dishes):
        received = OrderLine.objects.filter(
            order__status=Order.Status.CONFIRMED, order__menu__delivery_date__lt=timezone.localdate()
        ).values_list("order__student_id", "dish_id").distinct()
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
        # The demo student rated what they received the last two weeks.
        by_name = {d.name: d for d in dishes}
        for name, stars, comment in [
            ("Curry de poulet, riz basmati", 5, "Très bon, bien épicé."),
            ("Chili sin carne, riz", 2, "Un peu fade."),
            ("Mafé de poulet, riz", 4, ""),
        ]:
            Rating.objects.create(student=student, dish=by_name[name], stars=stars, comment=comment)

    def create_issue(self, menu):
        order = Order.objects.filter(menu=menu, student__email__endswith=f"@{SYNTHETIC_DOMAIN}").first()
        if order:
            Issue.objects.create(order=order, category=Issue.Category.MISSING,
                                 message="Il manquait une boîte dans mon sac (4 portions au lieu de 5).")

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
