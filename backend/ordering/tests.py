from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User
from catalogue.models import Provider
from config.testing import PASSWORD, make_catalogue, make_menu, make_point, make_student
from ordering.models import Issue, Order, OrderLine, Rating, WeeklyMenu
from ordering.services import close_menu


class OrderApiTests(TestCase):
    """A menu of 2 dishes (curry with meat, vegan chili), ordered in dishes of 5 portions."""

    def setUp(self):
        self.provider, self.dishes, self.tags, self.allergens = make_catalogue()
        self.point = make_point()
        self.menu, self.items = make_menu(
            self.provider, {k: self.dishes[k] for k in ("curry", "chili")}, caps={"curry": 3}, points=[self.point]
        )
        self.student = make_student(point=self.point, liked=["riz"], tags=self.tags)
        self.client = APIClient()
        self.client.force_authenticate(self.student)

    def order(self, lines, slots=None, **extra):
        slots = slots or {}
        payload = {
            "menu_id": self.menu.id,
            "lines": [
                {"menu_item_id": self.items[k].id, "quantity": q, "slot": slots.get(k, 1)} for k, q in lines.items()
            ],
            "delivery_mode": "pickup",
            "collection_point_id": self.point.id,
            **extra,
        }
        return self.client.post("/api/orders/", payload, format="json")

    def test_week_needs_an_account(self):
        self.assertIn(APIClient().get("/api/week/").status_code, (401, 403))

    def test_week_returns_ranked_menu_and_basket(self):
        data = self.client.get("/api/week/").json()
        self.assertEqual(data["menu"]["id"], self.menu.id)
        self.assertTrue(data["menu"]["is_open"])
        self.assertEqual(len(data["items"]), 2)
        self.assertEqual([i["rank"] for i in data["items"]], [1, 2])
        self.assertEqual(data["items"][0]["price_per_meal"], str(Decimal(data["items"][0]["unit_price"]) / 5))
        self.assertEqual(data["budget"]["meals_per_week"], 10)
        self.assertEqual(data["budget"]["budget_per_meal"], "4.50")
        self.assertEqual((data["menu"]["min_dishes"], data["menu"]["dishes_ordered"]), (0, 0))  # no threshold
        # Fixed price: the same for every dish, whatever it costs the caterer.
        self.assertEqual({i["unit_price"] for i in data["items"]}, {"15.00"})
        self.assertEqual([s["number"] for s in data["menu"]["slots"]], [1, 2])
        # 2 different dishes, one per pickup slot, 30 € for a budget of 45 €.
        basket = data["suggested_basket"]
        self.assertEqual(sorted((line["quantity"], line["slot"]) for line in basket), [(1, 1), (1, 2)])
        self.assertEqual(len({line["menu_item_id"] for line in basket}), 2)
        self.assertIsNone(data["my_order"])

    def test_place_then_replace_the_order_of_the_week(self):
        """The order is paid when it is placed, so it is not changed any more: to replace it,
        the student cancels it (refunded) and orders again."""
        response = self.order({"curry": 1, "chili": 1}, slots={"chili": 2})
        self.assertEqual(response.status_code, 201, response.content)
        first = response.json()
        self.assertEqual(first["total"], "30.00")  # 2 dishes at the fixed price of 15 €
        order = Order.objects.get(pk=first["id"])
        # The caterer is paid the real cost of each dish: curry 22 € + chili 18.50 €.
        self.assertEqual((order.cost_total, order.margin), (Decimal("40.50"), Decimal("-10.50")))
        self.assertEqual((first["dishes"], first["portions"]), (2, 10))
        self.assertEqual(sorted(line["slot"] for line in first["lines"]), [1, 2])
        self.assertEqual((first["payment_status"], first["can_edit"], first["can_cancel"]), ("paid", False, True))

        response = self.order({"chili": 1})
        self.assertEqual(response.status_code, 400)
        self.assertIn("déjà payé", str(response.json()))

        cancelled = self.client.post(f"/api/orders/{first['id']}/cancel/").json()
        self.assertEqual((cancelled["status"], cancelled["payment_status"]), ("cancelled", "refunded"))

        response = self.order({"chili": 1})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Order.objects.filter(student=self.student, status="confirmed").count(), 1)
        self.assertEqual(response.json()["total"], "15.00")
        self.assertEqual(self.client.get("/api/week/").json()["my_order"]["id"], response.json()["id"])
        self.assertEqual(self.client.get("/api/week/").json()["menu"]["dishes_ordered"], 1)

    def test_home_delivery_adds_the_fee(self):
        response = self.order({"curry": 1}, delivery_mode="home", collection_point_id=None, delivery_address="")
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["delivery_fee"], "2.50")
        self.assertEqual(response.json()["total"], "17.50")
        self.assertIn("3 rue des Lilas", response.json()["delivery_address"])

    def test_rules(self):
        self.assertEqual(self.order({}).status_code, 400)
        self.assertEqual(self.order({"curry": 4}).status_code, 400)  # 3 dishes at most
        self.assertEqual(self.order({"curry": 3, "chili": 1}).status_code, 400)
        self.assertEqual(self.order({"curry": 1}, collection_point_id=None).status_code, 400)
        other_point = make_point("Point non livré")
        response = self.order({"curry": 1}, collection_point_id=other_point.id)
        self.assertEqual(response.status_code, 400)  # the caterer does not deliver there this week
        self.assertIn("ne livre pas", str(response.json()))

        # Capacity: 3 curries, 2 already taken by another student.
        other = make_student("other@test.fr", point=self.point)
        from ordering.services import place_order
        place_order(student=other, menu=self.menu, lines=[{"menu_item_id": self.items["curry"].id, "quantity": 2}],
                    delivery_mode="pickup", collection_point=self.point)
        self.assertEqual(self.order({"curry": 2}).status_code, 400)  # only 1 left
        self.assertEqual(self.order({"curry": 1}).status_code, 201)

        self.student.student_profile.allergens.add(self.allergens["lait"])
        response = self.order({"curry": 1})
        self.assertEqual(response.status_code, 400)
        self.assertIn("allergène", str(response.json()))

    def test_closed_menu_refuses_orders_and_cancellation(self):
        response = self.order({"curry": 1})
        order_id = response.json()["id"]
        self.menu.order_deadline = self.menu.created_at  # in the past
        self.menu.save()
        self.assertEqual(self.order({"chili": 1}).status_code, 400)
        self.assertEqual(self.client.post(f"/api/orders/{order_id}/cancel/").status_code, 400)

    def test_cancel_and_privacy(self):
        order_id = self.order({"curry": 1}).json()["id"]
        other = APIClient()
        other.force_authenticate(make_student("other@test.fr", point=self.point))
        self.assertEqual(other.get(f"/api/orders/{order_id}/").status_code, 404)
        self.assertEqual(other.post(f"/api/orders/{order_id}/cancel/").status_code, 404)

        response = self.client.post(f"/api/orders/{order_id}/cancel/")
        self.assertEqual(response.json()["status"], "cancelled")
        self.assertEqual(response.json()["tracking"]["code"], "cancelled")
        self.assertEqual(self.order({"chili": 1}).status_code, 201)  # can order again

    def test_rating_only_after_delivery(self):
        self.order({"curry": 1})
        response = self.client.post("/api/ratings/", {"dish_id": self.dishes["curry"].id, "stars": 5}, format="json")
        self.assertEqual(response.status_code, 400)

        past, past_items = make_menu(self.provider, {"curry": self.dishes["curry"]}, delivered=True, week_offset=-1)
        order = Order.objects.create(student=self.student, menu=past, collection_point=self.point)
        OrderLine.objects.create(order=order, menu_item=past_items["curry"], dish=self.dishes["curry"],
                                 dish_name="Curry", unit_price=Decimal("22.00"), quantity=1)
        response = self.client.post("/api/ratings/", {"dish_id": self.dishes["curry"].id, "stars": 5}, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        response = self.client.post("/api/ratings/", {"dish_id": self.dishes["curry"].id, "stars": 3, "comment": "Bof"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Rating.objects.get(student=self.student).stars, 3)
        orders = self.client.get("/api/orders/").json()
        self.assertTrue(next(o for o in orders if o["id"] == order.id)["can_rate"])

    def test_report_an_issue(self):
        order_id = self.order({"curry": 1}).json()["id"]
        response = self.client.post(f"/api/orders/{order_id}/issues/", {"category": "missing", "message": "Il manque un plat"}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Issue.objects.get().status, "open")


class ThresholdTests(TestCase):
    """A menu with a threshold (min_dishes = 4) goes to the caterer only if 4 dishes were ordered.
    By default there is no threshold (min_dishes = 0): the menu is always cooked."""

    def setUp(self):
        self.provider, self.dishes, _, _ = make_catalogue()
        self.point = make_point()
        self.menu, self.items = make_menu(
            self.provider, {k: self.dishes[k] for k in ("curry", "chili")}, points=[self.point], min_dishes=4
        )

    def order(self, email, quantity):
        from ordering.services import place_order
        place_order(student=make_student(email, point=self.point), menu=self.menu,
                    lines=[{"menu_item_id": self.items["chili"].id, "quantity": quantity}],
                    delivery_mode="pickup", collection_point=self.point)

    def test_below_the_threshold_the_menu_and_its_orders_are_cancelled(self):
        self.order("a@test.fr", 2)
        self.order("b@test.fr", 1)
        self.assertEqual(close_menu(self.menu), WeeklyMenu.Status.CANCELLED)
        order = Order.objects.get(student__email="a@test.fr")
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertIn("moins de 4 plats", order.tracking()[1])

    def test_without_threshold_even_one_dish_is_cooked(self):
        self.menu.min_dishes = 0
        self.menu.save()
        self.order("a@test.fr", 1)
        self.assertEqual(close_menu(self.menu), WeeklyMenu.Status.SENT)
        self.assertEqual(Order.objects.get().status, Order.Status.CONFIRMED)

    def test_threshold_reached_the_menu_is_sent(self):
        self.order("a@test.fr", 2)
        self.order("b@test.fr", 2)
        self.assertEqual(close_menu(self.menu), WeeklyMenu.Status.SENT)
        self.assertEqual(Order.objects.filter(status=Order.Status.CONFIRMED).count(), 2)

    def test_close_menus_command_only_closes_menus_past_their_deadline(self):
        from io import StringIO

        from django.core.management import call_command
        call_command("close_menus", stdout=StringIO())
        self.menu.refresh_from_db()
        self.assertEqual(self.menu.status, WeeklyMenu.Status.PUBLISHED)  # still open
        WeeklyMenu.objects.filter(pk=self.menu.pk).update(order_deadline=self.menu.created_at)
        call_command("close_menus", stdout=StringIO())
        self.menu.refresh_from_db()
        self.assertEqual(self.menu.status, WeeklyMenu.Status.CANCELLED)  # 0 dish ordered

    def test_publishing_needs_8_to_10_dishes_with_4_vegetarian(self):
        from config.testing import make_full_menu_dishes
        full = list(make_full_menu_dishes(self.provider, self.dishes).values())  # 8 dishes, 4 vegetarian
        self.assertEqual(self.menu.menu_problems(dishes=full), [])
        self.assertIn("entre 8 et 10 plats", " ".join(self.menu.menu_problems()))  # 2 dishes
        meat_only = [d for d in full if not d.is_vegetarian] + [self.dishes["curry"]] * 4
        self.assertIn("4 plats végétariens", " ".join(self.menu.menu_problems(dishes=meat_only)))
        self.assertIn("aucun plat", " ".join(self.menu.menu_problems(dishes=[])))

    def test_an_empty_menu_gets_8_dishes_in_rotation(self):
        from config.testing import make_full_menu_dishes
        from ordering.models import WeeklyMenu as Menu
        make_full_menu_dishes(self.provider, self.dishes)  # catalogue: 9 dishes, 3 meat, 1 fish, 5 vegetarian
        menu = Menu.objects.create(provider=self.provider, week_start=self.menu.week_start + timedelta(days=7),
                                   order_deadline=self.menu.order_deadline, delivery_date=self.menu.delivery_date)
        self.assertEqual(menu.fill_with_catalogue(), 8)
        chosen = [item.dish for item in menu.items.all()]
        self.assertGreaterEqual(sum(d.is_vegetarian for d in chosen), 4)
        # Rotation: the dishes of the previous week (curry, chili) come after the others.
        self.assertNotIn(self.dishes["curry"], chosen[:2])
        self.assertEqual(menu.fill_with_catalogue(), 0)  # only when empty


class ProviderApiTests(TestCase):
    def setUp(self):
        self.provider, self.dishes, _, _ = make_catalogue()
        self.point = make_point()
        self.menu, self.items = make_menu(
            self.provider, {k: self.dishes[k] for k in ("curry", "chili")}, points=[self.point]
        )
        self.student = make_student(point=self.point)
        client = APIClient()
        client.force_authenticate(self.student)
        response = client.post("/api/orders/", {
            "menu_id": self.menu.id, "delivery_mode": "pickup", "collection_point_id": self.point.id,
            "lines": [{"menu_item_id": self.items["curry"].id, "quantity": 1, "slot": 1},
                      {"menu_item_id": self.items["chili"].id, "quantity": 1, "slot": 2}],
        }, format="json")
        assert response.status_code == 201, response.content
        self.provider_user = User.objects.create_user(email="traiteur@test.fr", password=PASSWORD)
        self.provider.members.add(self.provider_user)

    def test_student_cannot_see_the_provider_space(self):
        client = APIClient()
        client.force_authenticate(self.student)
        self.assertEqual(client.get("/api/provider/menus/").status_code, 403)

    def test_provider_sees_grouped_orders_of_its_menus_only(self):
        client = APIClient()
        client.force_authenticate(self.provider_user)
        self.assertEqual(client.get("/api/me/").json()["role"], "provider")
        menus = client.get("/api/provider/menus/").json()
        self.assertEqual(
            [(m["id"], m["orders_count"], m["dishes_total"], m["portions_total"]) for m in menus],
            [(self.menu.id, 1, 2, 10)],
        )

        production = client.get(f"/api/provider/menus/{self.menu.id}/production/").json()
        curry = next(d for d in production["dishes"] if d["dish_name"] == "Curry de poulet")
        self.assertEqual(
            (curry["total_dishes"], curry["total_portions"], curry["slot_1"], curry["slot_2"], curry["by_point_list"]),
            (1, 5, 1, 0, [1]),
        )
        self.assertFalse(production["has_threshold"])  # no threshold by default
        self.assertEqual(production["cost_total"], "40.50")  # what the caterer is paid: 22 € + 18.50 €
        self.assertNotIn("margin_total", production)  # the difference is for the team only
        self.assertEqual(production["distribution"][0]["group"], "Point test")

        csv = client.get(f"/api/provider/menus/{self.menu.id}/export/?kind=production")
        self.assertEqual(csv["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn("Curry de poulet;22,00;1;5;1;0;1;0", csv.content.decode("utf-8-sig"))
        distribution = client.get(f"/api/provider/menus/{self.menu.id}/export/?kind=distribution").content.decode("utf-8-sig")
        self.assertNotIn("etudiant@test.fr", distribution)  # no e-mail for the provider

        stranger = User.objects.create_user(email="autre@test.fr", password=PASSWORD)
        Provider.objects.create(name="Autre traiteur").members.add(stranger)
        client.force_authenticate(stranger)
        self.assertEqual(client.get("/api/provider/menus/").json(), [])
        self.assertEqual(client.get(f"/api/provider/menus/{self.menu.id}/production/").status_code, 404)


class BackOfficeTests(TestCase):
    """Smoke tests of the Wagtail back-office used by the team."""

    def setUp(self):
        self.provider, self.dishes, _, _ = make_catalogue()
        self.point = make_point()
        self.menu, self.items = make_menu(
            self.provider, {k: self.dishes[k] for k in ("curry", "chili")}, points=[self.point]
        )
        make_student(point=self.point)
        self.admin = User.objects.create_superuser(email="admin@test.fr", password=PASSWORD)
        self.client.force_login(self.admin)

    def test_pages_render(self):
        for url in [
            "/cms/",
            "/cms/cabas/tableau-de-bord/",
            f"/cms/cabas/tableau-de-bord/?menu={self.menu.id}",
            "/cms/snippets/ordering/weeklymenu/",
            f"/cms/snippets/ordering/weeklymenu/edit/{self.menu.id}/",
            "/cms/snippets/ordering/order/",
            "/cms/snippets/ordering/collectionpoint/",
            "/cms/snippets/ordering/issue/",
            "/cms/snippets/ordering/rating/",
            "/cms/snippets/catalogue/dish/",
            f"/cms/snippets/catalogue/dish/edit/{self.dishes['curry'].id}/",
            "/cms/snippets/catalogue/provider/",
            "/cms/snippets/catalogue/ingredient/",
            "/cms/snippets/catalogue/pricingsettings/",
            "/cms/snippets/accounts/studentprofile/",
            "/cms/users/",
            "/cms/cabas/etudiants/",
        ]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_dashboard_export(self):
        response = self.client.get(f"/cms/cabas/export/{self.menu.id}/?kind=distribution")
        self.assertEqual(response.status_code, 200)
        self.assertIn("E-mail", response.content.decode("utf-8-sig"))

    def test_recap_of_the_orders_and_of_the_money(self):
        """Per week: who ordered what, with which caterer, paid by the student vs paid to the caterer."""
        from ordering.services import checkout
        checkout(
            student=User.objects.get(email="etudiant@test.fr"), menu=self.menu, delivery_mode="pickup",
            collection_point=self.point, lines=[{"menu_item_id": self.items["curry"].id, "quantity": 2, "slot": 1},
                                                {"menu_item_id": self.items["chili"].id, "quantity": 1, "slot": 2}],
        )
        week = self.client.get(f"/cms/cabas/export/{self.menu.id}/?kind=commandes").content.decode("utf-8-sig")
        # 3 dishes × 15 € = 45 € paid; 2 × 22 € + 18.50 € = 62.50 € paid to the caterer; −17.50 € for Cabas.
        self.assertIn("Traiteur test;Point test", week)
        self.assertIn(";3;45,00;Payée;62,50;-17,50", week)
        dashboard = self.client.get(f"/cms/cabas/tableau-de-bord/?menu={self.menu.id}")
        self.assertEqual(dashboard.context["summary"]["margin_total"], Decimal("-17.50"))
        students = self.client.get("/cms/cabas/etudiants/export/").content.decode("utf-8-sig")
        self.assertIn("etudiant@test.fr;;1;3;45,00;62,50;-17,50", students)

    def test_students_cannot_open_the_back_office(self):
        self.client.force_login(User.objects.get(email="etudiant@test.fr"))
        self.assertNotEqual(self.client.get("/cms/cabas/tableau-de-bord/").status_code, 200)

    def test_dashboard_shows_the_pickup_days_and_codes(self):
        from ordering.services import checkout
        menu, items = make_menu(self.provider, {"chili": self.dishes["chili"]}, points=[self.point],
                                week_offset=2, slots=3)
        order, _ = checkout(
            student=User.objects.get(email="etudiant@test.fr"), menu=menu, delivery_mode="pickup",
            collection_point=self.point, lines=[{"menu_item_id": items["chili"].id, "quantity": 2, "slot": 3}],
        )
        response = self.client.get(f"/cms/cabas/tableau-de-bord/?menu={menu.id}")
        self.assertContains(response, order.pickup_code)
        row = next(d for d in response.context["summary"]["dishes"] if d["dish_name"] == "Chili sin carne")
        self.assertEqual(row["by_day_list"], [0, 0, 2])  # one column per pickup day

    def test_cancelling_in_the_back_office_refunds_like_the_app(self):
        from ordering.services import checkout
        from ordering.wagtail_hooks import recompute_order_total as after_save
        order, _ = checkout(
            student=User.objects.get(email="etudiant@test.fr"), menu=self.menu, delivery_mode="pickup",
            collection_point=self.point, lines=[{"menu_item_id": self.items["chili"].id, "quantity": 1}],
        )
        # The team sets one order to "Annulée" in its form.
        order.status = Order.Status.CANCELLED
        order.save()
        after_save(None, order)
        order.refresh_from_db()
        self.assertEqual((order.payment_status, order.cancel_reason), ("refunded", "team"))
        self.assertEqual(order.tracking()[1], "Annulée. Paiement remboursé.")

        # The team sets a whole menu to "Annulé": every paid order is refunded.
        other = make_student("autre-etudiant@test.fr", point=self.point)
        paid, _ = checkout(student=other, menu=self.menu, delivery_mode="pickup", collection_point=self.point,
                           lines=[{"menu_item_id": self.items["chili"].id, "quantity": 1}])
        self.menu.status = WeeklyMenu.Status.CANCELLED
        self.menu.save()
        after_save(None, self.menu)
        paid.refresh_from_db()
        # No threshold on this menu: it is a decision of the team, not a threshold not reached.
        self.assertEqual((paid.status, paid.payment_status, paid.cancel_reason), ("cancelled", "refunded", "team"))


class SeedDemoTests(TestCase):
    def test_seed_demo_builds_menus_of_two_dishes_with_computed_prices(self):
        from io import StringIO

        from django.core.management import call_command

        from catalogue.models import Dish
        call_command("seed_demo", stdout=StringIO())
        call_command("seed_demo", "--reset", stdout=StringIO())  # can be run again
        self.assertTrue(all(d.price == d.computed_price for d in Dish.objects.all()))
        current = WeeklyMenu.current()
        self.assertEqual(current.menu_problems(), [])
        self.assertGreaterEqual(current.dishes_ordered(), current.min_dishes)
        self.assertTrue(all(line.quantity <= 3 for line in OrderLine.objects.all()))

    def test_seed_demo_follows_the_order_rules(self):
        from io import StringIO

        from django.core.management import call_command

        from catalogue.models import Dish
        call_command("seed_demo", stdout=StringIO())
        self.assertEqual(Dish.objects.count(), 16)
        self.assertEqual(Dish.objects.filter(category="fish").count(), 3)
        menus = list(WeeklyMenu.objects.order_by("week_start"))
        self.assertEqual(
            [m.status for m in menus], ["archived", "archived", "archived", "sent", "published", "draft"]
        )
        for menu in menus:
            self.assertTrue(8 <= menu.items.count() <= 10)  # 8 to 10 recipes, changed every week
            self.assertEqual(menu.menu_problems(), [])  # orders close 7 days before the first pickup, 2 or 3 days
        current = WeeklyMenu.current()
        self.assertEqual((current.status, len(current.slots)), ("published", 3))
        # Three demo accounts, one per role.
        roles = {u.email: u.role for u in User.objects.filter(email__endswith="@cabas.local")}
        self.assertEqual(sorted(roles.values()), ["admin", "provider", "student"])
        student = next(User.objects.get(email=email) for email, role in roles.items() if role == "student")
        states = {(o.menu.status, o.status, o.payment_status) for o in Order.objects.filter(student=student)}
        self.assertEqual(states, {("archived", "confirmed", "paid"), ("sent", "confirmed", "paid")})
        # Every order was paid (demo payment) and every active one has its pickup code.
        self.assertFalse(Order.objects.filter(payment_status="pending").exists())
        self.assertFalse(Order.objects.filter(status="confirmed", pickup_code="").exists())
        self.assertFalse(Order.objects.exclude(payment_reference__startswith="DEMO-").exists())
