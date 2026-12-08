"""Fixed price of the dishes, preparation cost, and the exports of the back-office lists."""
from datetime import timedelta
from decimal import Decimal

from django.test import TestCase

from catalogue.models import PricingSettings
from config.testing import make_admin, make_catalogue, make_menu, make_point, make_student
from ordering.models import WeeklyMenu
from ordering.services import checkout


class FixedPriceTests(TestCase):
    def setUp(self):
        self.provider, self.dishes, self.tags, _ = make_catalogue()
        self.point = make_point()
        self.menu, self.items = make_menu(
            self.provider, {k: self.dishes[k] for k in ("curry", "chili")}, points=[self.point], fixed_price=True
        )
        self.student = make_student(point=self.point)

    def pay(self, lines, student=None):
        order, _ = checkout(
            student=student or self.student, menu=self.menu, delivery_mode="pickup", collection_point=self.point,
            lines=[{"menu_item_id": self.items[k].id, "quantity": q} for k, q in lines.items()],
        )
        return order

    def test_price_grid_of_the_profitability_model(self):
        grid = PricingSettings.load().fixed_prices()
        self.assertEqual(
            [(p["portions"], p["price"]) for p in grid],
            [(5, Decimal("16.50")), (10, Decimal("33.00")), (15, Decimal("49.50"))],
        )

    def test_every_dish_has_the_fixed_price(self):
        self.assertEqual({item.unit_price for item in self.items.values()}, {Decimal("16.50")})

    def test_order_keeps_what_is_paid_and_what_it_costs(self):
        order = self.pay({"curry": 2, "chili": 1})  # 15 portions
        self.assertEqual(order.total, Decimal("49.50"))
        # Base prices: curry 22,00 €, chili 18,50 € → cost 62,50 €, Cabas pays 13,00 €.
        self.assertEqual(order.preparation_cost, Decimal("62.50"))
        self.assertEqual(order.price_gap, Decimal("-13.00"))
        # A later change of the base price does not change a past order.
        self.dishes["curry"].price = Decimal("10.00")
        self.dishes["curry"].save()
        order.refresh_from_db()
        self.assertEqual(order.preparation_cost, Decimal("62.50"))

    def test_order_and_student_columns(self):
        self.pay({"chili": 1})
        other = make_student("autre@test.fr", point=self.point)
        order = self.pay({"curry": 1}, student=other)
        self.assertEqual(order.caterer(), "Traiteur test")  # who cooks the order
        self.assertTrue(order.pickup_days())
        self.assertEqual((order.paid(), order.cost(), order.gap()), (Decimal("16.50"), Decimal("22.00"), Decimal("-5.50")))
        profile = other.student_profile
        self.assertEqual((profile.orders_count(), profile.portions_ordered(), profile.gap()), (1, 5, Decimal("-5.50")))


class ListExportTests(TestCase):
    """The existing lists Commandes and Étudiants: new columns, and PDF next to CSV and Excel."""

    def setUp(self):
        provider, dishes, _, _ = make_catalogue()
        point = make_point()
        self.menu, items = make_menu(provider, {"chili": dishes["chili"]}, points=[point], fixed_price=True)
        self.student = make_student(point=point)
        checkout(student=self.student, menu=self.menu, delivery_mode="pickup", collection_point=point,
                 lines=[{"menu_item_id": items["chili"].id, "quantity": 1}])
        self.admin = make_admin()

    def test_lists_and_exports(self):
        self.client.force_login(self.admin)
        orders = f"/cms/snippets/ordering/order/?menu={self.menu.id}"
        students = "/cms/snippets/accounts/studentprofile/"
        for url in (orders, students):
            page = self.client.get(url)
            self.assertContains(page, "Coût préparation")
            self.assertContains(page, "Télécharger PDF")
        self.assertContains(self.client.get(f"/cms/cabas/tableau-de-bord/?menu={self.menu.id}"), "aide Cabas")

        csv = b"".join(self.client.get(orders + "&export=csv").streaming_content).decode()
        self.assertIn("Traiteur test", csv)
        self.assertTrue(self.client.get(orders + "&export=xlsx").getvalue().startswith(b"PK"))  # .xlsx = zip
        for url in (orders, students):
            pdf = self.client.get(url + ("&" if "?" in url else "?") + "export=pdf")
            self.assertEqual(pdf["Content-Type"], "application/pdf")
            self.assertTrue(pdf.content.startswith(b"%PDF"))

    def test_month_filter(self):
        """« Mois » = the orders whose first pickup day is in that month; the exports follow it."""
        self.client.force_login(self.admin)
        month = f"{self.menu.delivery_date:%Y-%m}"
        later, _ = make_menu(self.menu.provider, {}, week_offset=6, open=True)
        WeeklyMenu.objects.filter(pk=later.pk).update(delivery_date=self.menu.delivery_date + timedelta(days=45))
        later.refresh_from_db()
        other = f"{later.delivery_date:%Y-%m}"  # a month with a menu but without any order
        self.assertNotEqual(month, other)
        orders = "/cms/snippets/ordering/order/?mois="
        self.assertIn("Traiteur test", b"".join(self.client.get(orders + month + "&export=csv").streaming_content).decode())
        self.assertNotIn("Traiteur test", b"".join(self.client.get(orders + other + "&export=csv").streaming_content).decode())
        self.assertEqual(self.client.get(orders + month + "&export=pdf")["Content-Type"], "application/pdf")

        students = "/cms/snippets/accounts/studentprofile/?mois="
        page = self.client.get(students + month)
        self.assertContains(page, "16,50")  # what the student paid that month
        csv = b"".join(self.client.get(students + month + "&export=csv").streaming_content).decode()
        self.assertIn("16.50", csv)
        self.assertIn("-2.00", csv)  # chili: 16,50 € paid, 18,50 € cost

    def test_student_orders_link(self):
        """From the Étudiants list, « 1 commande » opens the Commandes list of that student."""
        self.client.force_login(self.admin)
        other = make_student("autre@test.fr", point=self.menu.collection_points.first())
        page = self.client.get("/cms/snippets/accounts/studentprofile/").content.decode()
        self.assertIn("/cms/snippets/ordering/order/?q=etudiant%40test.fr", page)
        orders = self.client.get("/cms/snippets/ordering/order/?q=etudiant%40test.fr").content.decode()
        self.assertIn("Chili sin carne", b"".join(
            self.client.get("/cms/snippets/ordering/order/?q=etudiant%40test.fr&export=csv").streaming_content
        ).decode())
        self.assertIn("Camille Test", orders)
        self.assertNotIn(other.email, b"".join(
            self.client.get("/cms/snippets/ordering/order/?q=etudiant%40test.fr&export=csv").streaming_content
        ).decode())

    def test_file_names(self):
        """The downloaded file says what it holds: student, then the week or month, or else the day of the export."""
        from django.utils import timezone

        self.client.force_login(self.admin)
        today = f"{timezone.localdate():%Y-%m-%d}"
        month = f"{self.menu.delivery_date:%Y-%m}"
        response = self.client.get(f"/cms/snippets/ordering/order/?q=etudiant%40test.fr&mois={month}&export=pdf")
        self.assertIn("cabas_commandes_Camille-TEST_", response["Content-Disposition"])
        self.assertNotIn(today, response["Content-Disposition"])  # the month is enough
        response = self.client.get("/cms/snippets/ordering/order/?q=etudiant%40test.fr&export=pdf")
        self.assertIn(f"cabas_commandes_Camille-TEST_{today}.pdf", response["Content-Disposition"])
        response = self.client.get(f"/cms/snippets/accounts/studentprofile/?mois={month}&export=xlsx")
        self.assertIn("cabas_etudiants_", response["Content-Disposition"])
        self.assertNotIn("é", response["Content-Disposition"])  # « décembre » → « decembre »
        response = self.client.get(f"/cms/snippets/ordering/order/?menu={self.menu.id}&export=csv")
        self.assertIn(f"cabas_commandes_semaine-du-{self.menu.week_start:%d-%m-%Y}.csv", response["Content-Disposition"])

    def test_students_cannot_export(self):
        self.client.force_login(self.student)
        self.assertNotEqual(self.client.get("/cms/snippets/ordering/order/?export=pdf").status_code, 200)
