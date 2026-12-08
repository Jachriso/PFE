from decimal import Decimal

from django.test import TestCase

from catalogue.models import Diet
from config.testing import make_catalogue, make_menu, make_point, make_student
from ordering.models import Order, OrderLine, Rating

from .engine import cosine, pop01, recommend, student_vector, suggest_basket


class MathTests(TestCase):
    def test_cosine(self):
        self.assertAlmostEqual(cosine({"a": 1, "b": 1}, {"a": 1, "b": 1}), 1.0)
        self.assertEqual(cosine({"a": 1}, {"b": 1}), 0.0)
        self.assertEqual(cosine({}, {"a": 1}), 0.0)

    def test_pop01_rescales_log_popularity(self):
        scores = pop01({1: 0, 2: 9, 3: 99})
        self.assertEqual(scores[1], 0.0)
        self.assertEqual(scores[3], 1.0)
        self.assertAlmostEqual(scores[2], 0.5, places=2)
        self.assertEqual(pop01({1: 4, 2: 4}), {1: 0.0, 2: 0.0})


class RecommendTests(TestCase):
    def setUp(self):
        self.provider, self.dishes, self.tags, self.allergens = make_catalogue()
        self.point = make_point()
        self.menu, self.items = make_menu(self.provider, self.dishes)

    def names(self, recs, compatible=True):
        return [r.menu_item.dish.name for r in recs if r.compatible == compatible]

    def test_vegan_and_allergy_are_hard_filters(self):
        user = make_student(diet=Diet.VEGAN, point=self.point)
        recs = recommend(self.menu, user)
        self.assertEqual(self.names(recs), ["Chili sin carne"])
        self.assertTrue(all(not r.compatible for r in recs[1:]), "incompatible dishes come last")

        allergic = make_student("b@test.fr", allergens=[self.allergens["arachides"]], point=self.point)
        mafe = next(r for r in recommend(self.menu, allergic) if r.menu_item.dish.name == "Mafé")
        self.assertFalse(mafe.compatible)
        self.assertIn("Contient : arachides", mafe.warnings)

    def test_no_pork_and_halal(self):
        user = make_student(diet=Diet.NO_PORK, point=self.point)
        self.assertNotIn("Petit salé", self.names(recommend(self.menu, user)))
        halal = make_student("h@test.fr", diet=Diet.HALAL, point=self.point)
        self.assertEqual(set(self.names(recommend(self.menu, halal))), {"Curry de poulet", "Mafé", "Chili sin carne"})

    def test_liked_tags_come_first(self):
        user = make_student(liked=["pates"], tags=self.tags, point=self.point)
        recs = recommend(self.menu, user)
        self.assertEqual(recs[0].menu_item.dish.name, "Gratin de pâtes")
        self.assertIn("Vous aimez : pates", recs[0].reasons)

    def test_cold_start_uses_popularity(self):
        others = [make_student(f"o{i}@test.fr", point=self.point) for i in range(3)]
        for other in others:
            order = Order.objects.create(student=other, menu=self.menu, collection_point=self.point)
            item = self.items["sale"]
            OrderLine.objects.create(order=order, menu_item=item, dish=item.dish, dish_name="x",
                                     unit_price=item.unit_price, quantity=2)
        newcomer = make_student("new@test.fr", point=self.point)
        recs = recommend(self.menu, newcomer)
        self.assertEqual(recs[0].menu_item.dish.name, "Petit salé")
        self.assertEqual(recs[0].popularity, 1.0)

    def test_ratings_move_dishes(self):
        user = make_student(liked=["riz"], tags=self.tags, point=self.point)
        Rating.objects.create(student=user, dish=self.dishes["curry"], stars=1)
        recs = recommend(self.menu, user)
        curry = next(r for r in recs if r.menu_item.dish.name == "Curry de poulet")
        self.assertIn("Vous l'aviez noté 1/5", curry.warnings)
        self.assertGreater(self.names(recs).index("Curry de poulet"), self.names(recs).index("Chili sin carne"))

    def test_student_vector_fold_in(self):
        vec = student_vector(["riz"], [(self.dishes["gratin"], 5), (self.dishes["sale"], 1)])
        self.assertEqual(vec["riz"], 1.0)
        self.assertEqual(vec["pates"], 1.0)
        self.assertEqual(vec["legumineuses"], -0.5)


class BasketTests(TestCase):
    def setUp(self):
        self.provider, self.dishes, self.tags, _ = make_catalogue()
        self.point = make_point()
        self.menu, self.items = make_menu(self.provider, {k: self.dishes[k] for k in ("curry", "chili")})

    def test_two_different_dishes_one_per_slot_within_budget(self):
        user = make_student(point=self.point, dishes=2, budget="45")
        basket = suggest_basket(recommend(self.menu, user), 2, Decimal("45"))
        self.assertEqual(sorted((q, slot) for _, q, slot in basket), [(1, 1), (1, 2)])
        self.assertEqual({item.id for item, _, _ in basket}, {self.items["curry"].id, self.items["chili"].id})
        self.assertLessEqual(sum(item.unit_price * q for item, q, _ in basket), Decimal("45"))

    def test_one_compatible_dish_is_taken_twice(self):
        user = make_student(diet=Diet.VEGAN, point=self.point)
        basket = suggest_basket(recommend(self.menu, user), 2, Decimal("45"))
        self.assertEqual(basket, [(self.items["chili"], 1, 1), (self.items["chili"], 1, 2)])

    def test_basket_stops_at_budget_and_capacity(self):
        user = make_student(diet=Diet.VEGAN, point=self.point)
        self.items["chili"].max_dishes = 1
        self.items["chili"].save()
        basket = suggest_basket(recommend(self.menu, user), 2, Decimal("45"))
        self.assertEqual(basket, [(self.items["chili"], 1, 1)])
        poor = make_student("p@test.fr", point=self.point)
        basket = suggest_basket(recommend(self.menu, poor), 2, Decimal("20"))
        self.assertEqual(len(basket), 1)  # 20 €: one dish at the fixed price of 15 €
        self.assertEqual(suggest_basket(recommend(self.menu, poor), 2, Decimal("10")), [])

    def test_three_dishes_a_week(self):
        user = make_student(point=self.point, dishes=3, budget="45")
        basket = suggest_basket(recommend(self.menu, user), 3, Decimal("45"))
        self.assertEqual(sum(q for _, q, _ in basket), 3)  # 3 × 15 € = 45 €

    def test_every_dish_has_the_same_fixed_price(self):
        # 12 € for 1 dish = 2,40 € per meal: every dish (3 € per meal) is above the budget.
        user = make_student(point=self.point, dishes=1, budget="12")
        recs = recommend(self.menu, user)
        self.assertEqual({r.menu_item.unit_price for r in recs}, {Decimal("15.00")})
        self.assertTrue(all(any("Au-dessus" in w for w in r.warnings) for r in recs))
