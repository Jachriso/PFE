"""Three profiles: student, caterer (provider), administrator.

Only the student orders. The caterer and the administrator get a 403 from the API itself:
hiding the tabs in the app is not what protects.
"""
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import get_profile
from config.testing import make_admin, make_catalogue, make_menu, make_point, make_provider_user, make_student
from ordering.models import Order


def api_client(user=None):
    client = APIClient()
    if user is not None:
        client.force_authenticate(user)
    return client


def call(client, method, url, data=None):
    send = getattr(client, method)
    return send(url) if data is None else send(url, data, format="json")


class RolePermissionTests(TestCase):
    def setUp(self):
        self.provider, self.dishes, _, _ = make_catalogue()
        self.point = make_point()
        self.menu, self.items = make_menu(
            self.provider, {k: self.dishes[k] for k in ("curry", "chili")}, points=[self.point]
        )
        self.student = make_student(point=self.point)
        self.caterer = make_provider_user(self.provider)
        self.admin = make_admin()
        self.payload = {
            "menu_id": self.menu.id, "delivery_mode": "pickup", "collection_point_id": self.point.id,
            "lines": [{"menu_item_id": self.items["chili"].id, "quantity": 1, "slot": 1}],
        }

    def test_each_account_has_one_role(self):
        for user, role, admin_url in (
            (self.student, "student", None), (self.caterer, "provider", None), (self.admin, "admin", "/cms/"),
        ):
            me = api_client(user).get("/api/me/").json()
            self.assertEqual((user.role, me["role"], me["admin_url"]), (role, role, admin_url))
        # The caterer reads the contact details of their company on their profile page.
        self.assertEqual(api_client(self.caterer).get("/api/me/").json()["providers"][0]["name"], "Traiteur test")

    def test_only_the_student_orders(self):
        # A first order, cancelled, so that the routes of an existing order can be called.
        student = api_client(self.student)
        order_id = student.post("/api/orders/", self.payload, format="json").json()["id"]
        student.post(f"/api/orders/{order_id}/cancel/")

        # (method, url, body, status expected for the student)
        routes = [
            ("get", "/api/week/", None, 200),
            ("get", "/api/orders/", None, 200),
            ("get", f"/api/orders/{order_id}/", None, 200),
            ("post", "/api/orders/", self.payload, 201),
            ("post", f"/api/orders/{order_id}/cancel/", None, 200),
            ("post", f"/api/orders/{order_id}/issues/", {"category": "other", "message": "Test"}, 201),
            ("get", "/api/ratings/", None, 200),
            ("post", "/api/ratings/", {"dish_id": self.dishes["chili"].id, "stars": 4}, 400),  # not received yet
            ("get", "/api/me/profile/", None, 200),
            ("patch", "/api/me/profile/", {"school": "ECE"}, 200),
        ]
        for method, url, data, expected in routes:
            with self.subTest(method=method, url=url):
                for other in (self.caterer, self.admin):
                    response = call(api_client(other), method, url, data)
                    self.assertEqual(response.status_code, 403, f"{other.role}: {response.content[:200]}")
                self.assertIn(call(api_client(), method, url, data).status_code, (401, 403))
                self.assertEqual(call(student, method, url, data).status_code, expected)

        # The 403 says why, and nothing was written for the caterer or the administrator.
        self.assertIn("étudiant", api_client(self.admin).post("/api/orders/", self.payload, format="json").json()["detail"])
        self.assertEqual(set(Order.objects.values_list("student__email", flat=True)), {self.student.email})

    def test_an_administrator_with_a_student_profile_still_cannot_order(self):
        profile = get_profile(self.admin)
        profile.collection_point, profile.onboarding_completed = self.point, True
        profile.save()
        response = api_client(self.admin).post("/api/orders/", self.payload, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Order.objects.filter(student=self.admin).exists())

    def test_the_caterer_space_is_closed_to_students(self):
        read = [
            "/api/provider/menus/",
            f"/api/provider/menus/{self.menu.id}/production/",
            f"/api/provider/menus/{self.menu.id}/schedule/",
            f"/api/provider/menus/{self.menu.id}/export/?kind=production",
        ]
        for url in read:
            with self.subTest(url=url):
                self.assertEqual(api_client(self.student).get(url).status_code, 403)
                self.assertIn(api_client().get(url).status_code, (401, 403))
                self.assertEqual(api_client(self.caterer).get(url).status_code, 200)
                self.assertEqual(api_client(self.admin).get(url).status_code, 200)  # the team can read

        # Marking dishes "ready" / "handed over" is the job of the caterer only.
        ready = {"dish_id": self.dishes["chili"].id, "slot": 1}
        for user in (self.student, self.admin):
            client = api_client(user)
            response = client.post(f"/api/provider/menus/{self.menu.id}/mark-ready/", ready, format="json")
            self.assertEqual(response.status_code, 403)
            response = client.post("/api/provider/lines/1/status/", {"status": "ready"}, format="json")
            self.assertEqual(response.status_code, 403)

    def test_the_figures_of_the_team_are_for_the_team(self):
        for user in (self.student, self.caterer):
            self.assertEqual(api_client(user).get("/api/admin/summary/").status_code, 403)
        self.assertIn(api_client().get("/api/admin/summary/").status_code, (401, 403))

        api_client(self.student).post("/api/orders/", self.payload, format="json")
        data = api_client(self.admin).get("/api/admin/summary/").json()
        self.assertEqual(
            (data["menu"]["id"], data["orders_count"], data["dishes_ordered"], data["min_dishes"]),
            (self.menu.id, 1, 1, 0),  # no threshold
        )
        self.assertEqual((data["revenue_total"], data["students_count"], data["open_issues_count"]), ("15.00", 1, 0))
        # 1 chili: 15 € paid by the student, 18.50 € paid to the caterer, −3.50 € for Cabas.
        self.assertEqual((data["cost_total"], data["margin_total"]), ("18.50", "-3.50"))
