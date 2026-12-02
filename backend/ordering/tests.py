from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User
from catalogue.models import Provider
from config.testing import PASSWORD, make_catalogue, make_menu, make_point, make_student
from ordering.models import Issue, Order, OrderLine, Rating


class OrderApiTests(TestCase):
    def setUp(self):
        self.provider, self.dishes, self.tags, self.allergens = make_catalogue()
        self.point = make_point()
        self.menu, self.items = make_menu(self.provider, self.dishes, caps={"mafe": 3})
        self.student = make_student(point=self.point, liked=["riz"], tags=self.tags)
        self.client = APIClient()
        self.client.force_authenticate(self.student)

    def order(self, lines, **extra):
        payload = {
            "menu_id": self.menu.id,
            "lines": [{"menu_item_id": self.items[k].id, "quantity": q} for k, q in lines.items()],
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
        self.assertEqual(len(data["items"]), 5)
        self.assertEqual([i["rank"] for i in data["items"]], [1, 2, 3, 4, 5])
        self.assertEqual(sum(line["quantity"] for line in data["suggested_basket"]), 10)
        self.assertIsNone(data["my_order"])

    def test_place_then_replace_the_order_of_the_week(self):
        response = self.order({"curry": 2, "chili": 3})
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["total"], "19.90")
        self.assertEqual(response.json()["portions"], 5)

        response = self.order({"gratin": 1})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Order.objects.filter(student=self.student, status="confirmed").count(), 1)
        self.assertEqual(response.json()["total"], "3.90")
        self.assertEqual(self.client.get("/api/week/").json()["my_order"]["id"], response.json()["id"])

    def test_home_delivery_adds_the_fee(self):
        response = self.order({"curry": 1}, delivery_mode="home", collection_point_id=None, delivery_address="")
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["delivery_fee"], "2.50")
        self.assertEqual(response.json()["total"], "6.90")
        self.assertIn("3 rue des Lilas", response.json()["delivery_address"])

    def test_rules(self):
        self.assertEqual(self.order({}).status_code, 400)
        self.assertEqual(self.order({"curry": 15}).status_code, 400)
        self.assertEqual(self.order({"mafe": 4}).status_code, 400)  # only 3 portions left
        self.assertEqual(self.order({"curry": 1}, collection_point_id=None).status_code, 400)

        self.student.student_profile.allergens.add(self.allergens["lait"])
        response = self.order({"curry": 1})
        self.assertEqual(response.status_code, 400)
        self.assertIn("allergène", str(response.json()))

    def test_closed_menu_refuses_orders_and_cancellation(self):
        response = self.order({"curry": 1})
        order_id = response.json()["id"]
        self.menu.order_deadline = self.menu.created_at  # in the past
        self.menu.save()
        self.assertEqual(self.order({"curry": 2}).status_code, 400)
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
                                 dish_name="Curry", unit_price=Decimal("4.40"), quantity=2)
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


class ProviderApiTests(TestCase):
    def setUp(self):
        self.provider, self.dishes, _, _ = make_catalogue()
        self.point = make_point()
        self.menu, self.items = make_menu(self.provider, self.dishes)
        self.student = make_student(point=self.point)
        client = APIClient()
        client.force_authenticate(self.student)
        client.post("/api/orders/", {
            "menu_id": self.menu.id, "delivery_mode": "pickup", "collection_point_id": self.point.id,
            "lines": [{"menu_item_id": self.items["curry"].id, "quantity": 2}, {"menu_item_id": self.items["chili"].id, "quantity": 1}],
        }, format="json")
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
        self.assertEqual([(m["id"], m["orders_count"], m["portions_total"]) for m in menus], [(self.menu.id, 1, 3)])

        production = client.get(f"/api/provider/menus/{self.menu.id}/production/").json()
        curry = next(d for d in production["dishes"] if d["dish_name"] == "Curry de poulet")
        self.assertEqual((curry["total_portions"], curry["by_point_list"]), (2, [2]))
        self.assertEqual(production["distribution"][0]["group"], "Point test")

        csv = client.get(f"/api/provider/menus/{self.menu.id}/export/?kind=production")
        self.assertEqual(csv["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn("Curry de poulet;4,40;2;2;0", csv.content.decode("utf-8-sig"))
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
        self.menu, self.items = make_menu(self.provider, self.dishes)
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
            "/cms/snippets/accounts/studentprofile/",
            "/cms/users/",
        ]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_dashboard_export(self):
        response = self.client.get(f"/cms/cabas/export/{self.menu.id}/?kind=distribution")
        self.assertEqual(response.status_code, 200)
        self.assertIn("E-mail", response.content.decode("utf-8-sig"))

    def test_students_cannot_open_the_back_office(self):
        self.client.force_login(User.objects.get(email="etudiant@test.fr"))
        self.assertNotEqual(self.client.get("/cms/cabas/tableau-de-bord/").status_code, 200)
