import tempfile
from decimal import Decimal
from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from catalogue.models import Dish, DishIngredient, Ingredient, PricingSettings, Provider


class PriceTests(TestCase):
    """The price of a dish is computed from its ingredients, as in the economic model (Excel v5)."""

    def setUp(self):
        self.dish = Dish.objects.create(provider=Provider.objects.create(name="T"), name="Dahl", price=Decimal("16"))
        # 1 kg for 10 € with no VAT, 100 g per portion: 1,00 € of ingredients per portion.
        self.lentils = Ingredient.objects.create(
            name="Lentilles", pack_quantity=Decimal("1000"), unit="g", pack_price_ht=Decimal("10"), vat_rate=0
        )

    def test_no_recipe_no_computed_price(self):
        self.assertIsNone(self.dish.price_breakdown())
        self.assertIsNone(self.dish.computed_price)

    def test_formula(self):
        DishIngredient.objects.create(dish=self.dish, ingredient=self.lentils, quantity_per_portion=Decimal("100"))
        b = self.dish.price_breakdown()
        # ingredients 1,00 x 1,03 (ratés) ; labour (1,5 h / 60 portions + 3 min) x 20 €/h = 1,50 ; box 0,13
        # (1,03 + 1,50 + 0,127) / (1 - 12,5 %) x 1,025 = 3,11 € per meal, 15,56 € the dish of 5.
        self.assertEqual(
            (b["ingredients"], b["labour"], b["box"], b["meal_price"], b["dish_price"]),
            (Decimal("1.03"), Decimal("1.50"), Decimal("0.13"), Decimal("3.11"), Decimal("15.56")),
        )
        self.dish.refresh_costs()
        self.assertEqual(Dish.objects.get(pk=self.dish.pk).computed_price, Decimal("15.56"))
        self.assertEqual(self.dish.price_per_meal, Decimal("3.20"))  # the price chosen: 16 € / 5

    def test_a_new_ingredient_price_or_scale_updates_the_dishes(self):
        DishIngredient.objects.create(dish=self.dish, ingredient=self.lentils, quantity_per_portion=Decimal("100"))
        self.dish.refresh_costs()
        self.lentils.pack_price_ht = Decimal("20")
        self.lentils.save()
        self.assertEqual(Dish.objects.get(pk=self.dish.pk).cost_ingredients, Decimal("2.06"))
        settings = PricingSettings.load()
        settings.hourly_rate = Decimal("30")
        settings.save()
        self.assertEqual(Dish.objects.get(pk=self.dish.pk).cost_labour, Decimal("2.25"))

    def test_import_ingredients_csv(self):
        content = (
            "nom;format;quantite;unite;prix_ht;tva;magasin;date\n"
            "Lentilles;;1000;g;12,00;0;Metro;2026-11-20\n"
            "Riz basmati;sac 5 kg;5000;g;9,49;;Metro;\n"
        )
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8") as file:
            file.write(content)
        out = StringIO()
        call_command("import_ingredients", file.name, stdout=out)
        self.assertIn("1 ingrédient(s) créé(s), 1 mis à jour", out.getvalue())
        self.lentils.refresh_from_db()
        self.assertEqual((self.lentils.pack_price_ht, self.lentils.price_source), (Decimal("12.00"), "Metro"))
        self.assertFalse(self.lentils.is_estimate)
        rice = Ingredient.objects.get(name="Riz basmati")
        self.assertEqual(rice.vat_rate, Decimal("0.0550"))
        self.assertTrue(rice.is_estimate)
