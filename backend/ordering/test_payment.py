"""Demo payment, pickup code, pickup days, the 4 steps of the tracking (ordered, confirmed,
ready, picked up), refunds and the rules of the back-office form."""
import logging
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from catalogue.models import Provider
from config.testing import (
    PASSWORD,
    make_admin,
    make_catalogue,
    make_full_menu_dishes,
    make_menu,
    make_point,
    make_provider_user,
    make_student,
)
from ordering.models import Order, OrderLine, WeeklyMenu
from ordering.services import close_menu

CARD_NUMBER = "4242424242424242"


def api_client(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def pass_the_deadline(menu):
    """The deadline of the menu was one hour ago (the menu is still "published")."""
    WeeklyMenu.objects.filter(pk=menu.pk).update(order_deadline=timezone.now() - timedelta(hours=1))


class RecordingHandler(logging.Handler):
    """Keeps everything the server logs, to check that no card number ends up in the logs."""

    def __init__(self):
        super().__init__(level=logging.DEBUG)
        self.messages = []

    def emit(self, record):
        self.messages.append(f"{record.getMessage()} {record.args!r}")


class PaymentAndTrackingTests(TestCase):
    """A menu with 3 pickup days and 2 dishes: curry (22 €) and chili (18.50 €)."""

    def setUp(self):
        self.provider, self.dishes, _, _ = make_catalogue()
        self.point = make_point()
        self.menu, self.items = make_menu(
            self.provider, {k: self.dishes[k] for k in ("curry", "chili")}, points=[self.point], slots=3
        )
        self.student = make_student(point=self.point)
        self.client = api_client(self.student)
        self.caterer_client = api_client(make_provider_user(self.provider))

    def order(self, lines, client=None, menu=None, items=None, **extra):
        """lines: {dish key: (dishes, pickup day)}"""
        items = items or self.items
        payload = {
            "menu_id": (menu or self.menu).id,
            "delivery_mode": "pickup",
            "collection_point_id": self.point.id,
            "lines": [{"menu_item_id": items[key].id, "quantity": q, "slot": day} for key, (q, day) in lines.items()],
            **extra,
        }
        return (client or self.client).post("/api/orders/", payload, format="json")

    def other_student_orders(self, email="other@test.fr", lines=None):
        """A second student: 2 more dishes, so that the threshold of 4 is reached."""
        response = self.order(lines or {"chili": (2, 1)}, client=api_client(make_student(email, point=self.point)))
        assert response.status_code == 201, response.content

    # --- Payment ---------------------------------------------------------------------------------

    def test_the_order_is_paid_and_gets_a_pickup_code(self):
        response = self.order({"curry": (1, 1), "chili": (1, 3)})
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertEqual((data["payment_status"], data["payment_status_label"]), ("paid", "Payée"))
        self.assertRegex(data["pickup_code"], r"^[A-HJ-NP-Z2-9]{6}$")  # neither 0/O nor 1/I
        self.assertIsNotNone(data["paid_at"])
        self.assertEqual(data["tracking"], {"code": "ordered", "label": "Commandé", "step": 1})
        order = Order.objects.get(pk=data["id"])
        self.assertTrue(order.payment_reference.startswith("DEMO-"))
        self.assertEqual(self.client.get(f"/api/orders/{order.id}/").json()["pickup_code"], order.pickup_code)

    def test_card_details_are_never_stored_nor_logged(self):
        """The card form is checked in the browser and not sent. Even if a client sent a card
        number to the API, nothing keeps it: not the database, not the answer, not the logs."""
        handler, root = RecordingHandler(), logging.getLogger()
        previous_level = root.level
        root.addHandler(handler)
        root.setLevel(logging.DEBUG)
        try:
            response = self.order({"curry": (1, 1)}, card_number=CARD_NUMBER, card_expiry="12/30", card_cvc="987")
        finally:
            root.removeHandler(handler)
            root.setLevel(previous_level)
        self.assertEqual(response.status_code, 201, response.content)
        stored = repr(list(Order.objects.values())) + repr(list(OrderLine.objects.values()))
        for text in (stored, response.content.decode(), " ".join(handler.messages)):
            self.assertNotIn(CARD_NUMBER, text)
            self.assertNotIn("12/30", text)
        card_fields = [f.name for f in Order._meta.get_fields() if any(w in f.name for w in ("card", "cvc", "pan"))]
        self.assertEqual(card_fields, [])  # the model has no place for a card

    def test_cancelling_before_the_deadline_refunds(self):
        order_id = self.order({"curry": (1, 1)}).json()["id"]
        response = self.client.post(f"/api/orders/{order_id}/cancel/")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual((data["status"], data["payment_status"], data["can_cancel"]), ("cancelled", "refunded", False))
        self.assertEqual(data["tracking"]["label"], "Annulée. Paiement remboursé.")
        self.assertEqual(data["pickup_code"], "")  # nothing to pick up any more
        self.assertEqual(Order.objects.get(pk=order_id).cancel_reason, "student")

    def test_month_budget(self):
        budget = self.client.get("/api/week/").json()["budget"]
        self.assertEqual((budget["monthly_budget"], budget["month_spent"]), ("200.00", "0.00"))
        self.assertEqual(budget["month"], str(self.menu.delivery_date.replace(day=1)))
        order_id = self.order({"curry": (1, 1), "chili": (1, 2)}).json()["id"]
        self.assertEqual(self.client.get("/api/week/").json()["budget"]["month_spent"], "30.00")  # 2 × 15 €
        self.client.post(f"/api/orders/{order_id}/cancel/")
        self.assertEqual(self.client.get("/api/week/").json()["budget"]["month_spent"], "0.00")

    # --- Pickup days -----------------------------------------------------------------------------

    def test_three_pickup_days(self):
        week = self.client.get("/api/week/").json()
        self.assertEqual([s["number"] for s in week["menu"]["slots"]], [1, 2, 3])
        # Orders close 7 days before the first pickup day.
        self.assertEqual(timezone.localdate(self.menu.order_deadline) + timedelta(days=7), self.menu.delivery_date)

        response = self.order({"curry": (1, 1), "chili": (1, 3)})
        self.assertEqual(response.status_code, 201, response.content)
        dates = {line["dish_name"]: line["pickup_date"] for line in response.json()["lines"]}
        self.assertEqual(dates, {
            "Curry de poulet": str(self.menu.delivery_date), "Chili sin carne": str(self.menu.third_delivery_date),
        })

        # A menu with 2 pickup days refuses the third one.
        two_days, items = make_menu(self.provider, {"chili": self.dishes["chili"]}, points=[self.point], week_offset=1)
        other = api_client(make_student("deux@test.fr", point=self.point))
        response = self.order({"chili": (1, 3)}, client=other, menu=two_days, items=items)
        self.assertEqual(response.status_code, 400)
        self.assertIn("jour de retrait", str(response.json()))

    def test_a_dish_is_rated_from_its_own_pickup_day(self):
        """A confirmed menu: first pickup day 2 days ago, second one tomorrow."""
        past, items = make_menu(self.provider, {k: self.dishes[k] for k in ("curry", "chili")},
                                delivered=True, week_offset=-1, points=[self.point])
        WeeklyMenu.objects.filter(pk=past.pk).update(status=WeeklyMenu.Status.SENT)
        order = Order.objects.create(student=self.student, menu=past, collection_point=self.point)
        for key, day in (("curry", 1), ("chili", 2)):
            OrderLine.objects.create(order=order, menu_item=items[key], dish=self.dishes[key], quantity=1, slot=day)

        def rate(key):
            return self.client.post("/api/ratings/", {"dish_id": self.dishes[key].id, "stars": 4}, format="json")

        self.assertEqual(rate("curry").status_code, 201)
        self.assertEqual(rate("chili").status_code, 400)
        lines = self.client.get(f"/api/orders/{order.id}/").json()["lines"]
        self.assertEqual({line["dish_name"]: line["can_rate"] for line in lines},
                         {"Curry de poulet": True, "Chili sin carne": False})

    # --- Tracking: ordered, confirmed, ready, picked up ---------------------------------------------

    def test_tracking_follows_the_four_steps(self):
        order_id = self.order({"curry": (1, 1), "chili": (1, 2)}).json()["id"]
        self.other_student_orders()  # 4 dishes: threshold reached
        order_url = f"/api/orders/{order_id}/"
        schedule_url = f"/api/provider/menus/{self.menu.id}/schedule/"
        ready_url = f"/api/provider/menus/{self.menu.id}/mark-ready/"
        line_url = "/api/provider/lines/{}/status/".format
        curry_ready = {"dish_id": self.dishes["curry"].id, "slot": 1}

        # 1. Ordered. The caterer already sees the orders, but does not prepare yet.
        self.assertEqual(self.client.get(order_url).json()["tracking"]["code"], "ordered")
        self.assertFalse(self.caterer_client.get(schedule_url).json()["can_update"])
        self.assertEqual(self.caterer_client.post(ready_url, curry_ready, format="json").status_code, 400)

        # 2. Confirmed: the deadline passes with the threshold reached. No scheduled task is
        #    needed, the menu is closed when a page is read.
        pass_the_deadline(self.menu)
        order = next(o for o in self.client.get("/api/orders/").json() if o["id"] == order_id)
        self.assertEqual((order["tracking"]["code"], order["tracking"]["step"]), ("confirmed", 2))
        self.assertEqual((order["can_cancel"], order["menu"]["status"]), (False, "sent"))
        self.assertEqual(self.client.post(f"/api/orders/{order_id}/cancel/").status_code, 400)

        # What the caterer sees: dishes to prepare per pickup day and per point relais.
        schedule = self.caterer_client.get(schedule_url).json()
        self.assertTrue(schedule["can_update"])
        self.assertEqual([(d["slot"], d["dishes_total"]) for d in schedule["days"]], [(1, 3), (2, 1), (3, 0)])
        point = schedule["days"][0]["points"][0]
        self.assertEqual(point["name"], "Point test")
        self.assertEqual([(d["dish_name"], d["quantity"], d["ready"]) for d in point["dishes"]],
                         [("Chili sin carne", 2, 0), ("Curry de poulet", 1, 0)])
        self.assertEqual({o["pickup_code"] for o in point["orders"]},
                         set(Order.objects.values_list("pickup_code", flat=True)))

        # 3. Ready. "Handed over" is refused before "ready"; the order is ready when all its dishes are.
        curry_line = OrderLine.objects.get(order_id=order_id, dish=self.dishes["curry"])
        chili_line = OrderLine.objects.get(order_id=order_id, dish=self.dishes["chili"])
        response = self.caterer_client.post(line_url(curry_line.id), {"status": "picked_up"}, format="json")
        self.assertEqual(response.status_code, 400)
        response = self.caterer_client.post(ready_url, curry_ready, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["days"][0]["ready_total"], 1)
        order = self.client.get(order_url).json()
        self.assertEqual({line["dish_name"]: line["tracking"]["code"] for line in order["lines"]},
                         {"Curry de poulet": "ready", "Chili sin carne": "confirmed"})
        self.assertEqual(order["tracking"]["code"], "confirmed")
        self.caterer_client.post(line_url(chili_line.id), {"status": "ready"}, format="json")
        self.assertEqual(self.client.get(order_url).json()["tracking"]["code"], "ready")

        # 4. Picked up: handed over to the student, who can then rate the dish.
        for line in (curry_line, chili_line):
            response = self.caterer_client.post(line_url(line.id), {"status": "picked_up"}, format="json")
            self.assertEqual(response.status_code, 200, response.content)
        order = self.client.get(order_url).json()
        self.assertEqual(order["tracking"], {"code": "picked_up", "label": "Retiré", "step": 4})
        self.assertTrue(all(line["can_rate"] for line in order["lines"]))
        response = self.client.post("/api/ratings/", {"dish_id": self.dishes["curry"].id, "stars": 5}, format="json")
        self.assertEqual(response.status_code, 201)

        # A wrong click of the caterer is undone.
        self.caterer_client.post(line_url(curry_line.id), {"status": "confirmed"}, format="json")
        curry_line.refresh_from_db()
        self.assertEqual((curry_line.ready_at, curry_line.picked_up_at), (None, None))

    def test_a_caterer_only_touches_its_own_orders(self):
        self.order({"curry": (1, 1)})
        self.other_student_orders()
        self.other_student_orders("third@test.fr", {"chili": (1, 1)})
        pass_the_deadline(self.menu)
        self.caterer_client.get("/api/provider/menus/")  # closes the menu: confirmed
        line = OrderLine.objects.get(dish=self.dishes["curry"])
        ready_url = f"/api/provider/menus/{self.menu.id}/mark-ready/"
        ready = {"dish_id": self.dishes["curry"].id, "slot": 1}

        stranger = User.objects.create_user(email="autre@test.fr", password=PASSWORD)
        Provider.objects.create(name="Autre traiteur").members.add(stranger)
        other = api_client(stranger)
        self.assertEqual(other.get(f"/api/provider/menus/{self.menu.id}/schedule/").status_code, 404)
        self.assertEqual(other.post(ready_url, ready, format="json").status_code, 404)
        response = other.post(f"/api/provider/lines/{line.id}/status/", {"status": "ready"}, format="json")
        self.assertEqual(response.status_code, 404)
        line.refresh_from_db()
        self.assertIsNone(line.ready_at)

        # "Ready" for one point relais only: another point changes nothing.
        self.caterer_client.post(ready_url, {**ready, "collection_point_id": make_point("Ailleurs").id}, format="json")
        line.refresh_from_db()
        self.assertIsNone(line.ready_at)
        self.caterer_client.post(ready_url, {**ready, "collection_point_id": self.point.id}, format="json")
        line.refresh_from_db()
        self.assertIsNotNone(line.ready_at)

    # --- Threshold -------------------------------------------------------------------------------

    def test_threshold_not_reached_the_order_is_cancelled_and_refunded(self):
        self.menu.min_dishes = 4  # no threshold by default: this menu has one
        self.menu.save()
        order_id = self.order({"curry": (1, 1)}).json()["id"]  # 1 dish for a threshold of 4
        pass_the_deadline(self.menu)
        week = self.client.get("/api/week/").json()  # reading the page closes the menu
        self.assertEqual(week["menu"]["status"], "cancelled")
        self.assertIsNone(week["my_order"])

        order = self.client.get(f"/api/orders/{order_id}/").json()
        self.assertEqual((order["status"], order["payment_status"], order["payment_status_label"]),
                         ("cancelled", "refunded", "Remboursée"))
        self.assertEqual((order["tracking"]["code"], order["tracking"]["step"]), ("cancelled", 0))
        self.assertIn("moins de 4 plats", order["tracking"]["label"])
        self.assertIn("remboursé", order["tracking"]["label"])
        self.assertEqual(order["pickup_code"], "")
        self.assertEqual(Order.objects.get(pk=order_id).cancel_reason, "threshold")
        self.assertEqual(week["budget"]["month_spent"], "0.00")

    def test_a_menu_is_closed_only_once(self):
        self.order({"curry": (1, 1), "chili": (1, 2)})
        self.other_student_orders()
        self.assertEqual(close_menu(self.menu), WeeklyMenu.Status.SENT)
        # Even if the count later fell under the threshold, a confirmed menu is not cancelled.
        Order.objects.filter(student__email="other@test.fr").update(status=Order.Status.CANCELLED)
        self.assertEqual(close_menu(WeeklyMenu.objects.get(pk=self.menu.pk)), WeeklyMenu.Status.SENT)
        order = Order.objects.get(student=self.student)
        self.assertEqual((order.status, order.payment_status), ("confirmed", "paid"))


class MenuRulesTests(TestCase):
    """What the back-office checks before a menu is published."""

    def setUp(self):
        self.provider, self.dishes, _, _ = make_catalogue()
        self.point = make_point()
        # A menu that follows the dish rules (8 dishes, 4 vegetarian): the tests check the dates.
        self.menu, _ = make_menu(self.provider, make_full_menu_dishes(self.provider, self.dishes), points=[self.point])
        self.admin = make_admin()

    def problems(self, **changes):
        for name, value in changes.items():
            setattr(self.menu, name, value)
        return " ".join(self.menu.menu_problems())

    def test_orders_close_seven_days_before_the_first_pickup_day(self):
        self.assertEqual(self.menu.menu_problems(), [])
        expected = self.menu.delivery_date - timedelta(days=7)
        self.assertEqual(self.menu.expected_deadline_date, expected)
        message = self.problems(order_deadline=self.menu.order_deadline + timedelta(days=2))
        self.assertIn("7 jours avant le premier jour de retrait", message)
        self.assertIn(f"{expected:%d/%m/%Y}", message)  # the message gives the right date

    def test_two_or_three_pickup_days_in_order(self):
        first = self.menu.delivery_date
        self.assertIn("jour de retrait 2", self.problems(second_delivery_date=None))
        self.assertIn("se suivre", self.problems(second_delivery_date=first))
        self.assertEqual(
            self.problems(second_delivery_date=first + timedelta(days=2), third_delivery_date=first + timedelta(days=4)),
            "",
        )
        self.assertEqual([s["number"] for s in self.menu.slots], [1, 2, 3])
        self.assertIn("se suivre", self.problems(third_delivery_date=first + timedelta(days=1)))

    def test_missing_dates_do_not_crash(self):
        self.menu.delivery_date = self.menu.second_delivery_date = self.menu.order_deadline = None
        self.assertEqual(self.menu.menu_problems(), [])  # the form itself reports the empty required fields

    def form(self, **changes):
        """The form of the back-office, filled like the page "Modifier le menu"."""
        from wagtail.admin.panels import get_edit_handler

        menu = WeeklyMenu.objects.get(pk=self.menu.pk)  # a form changes its instance: start from the saved menu
        data = {
            "provider": menu.provider_id,
            "title": "",
            "week_start": menu.week_start.isoformat(),
            "order_deadline": timezone.localtime(menu.order_deadline).strftime("%Y-%m-%d %H:%M"),
            "delivery_date": menu.delivery_date.isoformat(),
            "delivery_window": "18h – 20h",
            "second_delivery_date": menu.second_delivery_date.isoformat(),
            "second_delivery_window": "18h – 20h",
            "third_delivery_date": "",
            "third_delivery_window": "18h – 20h",
            "collection_points": [self.point.id],
            "min_dishes": 4,
            "status": "published",
            "home_delivery_fee": "2.50",
            "notes": "",
            "items-TOTAL_FORMS": 0, "items-INITIAL_FORMS": 0, "items-MIN_NUM_FORMS": 0, "items-MAX_NUM_FORMS": 1000,
            **changes,
        }
        return get_edit_handler(WeeklyMenu).get_form_class()(data, instance=menu, for_user=self.admin)

    def test_the_back_office_form_applies_the_rules(self):
        self.assertTrue(self.form().is_valid())
        late = timezone.localtime(self.menu.order_deadline + timedelta(days=3)).strftime("%Y-%m-%d %H:%M")
        form = self.form(order_deadline=late)
        self.assertFalse(form.is_valid())
        self.assertIn("7 jours avant le premier jour de retrait", str(form.errors))
        form = self.form(second_delivery_date="")
        self.assertFalse(form.is_valid())
        self.assertIn("jour de retrait 2", str(form.errors))
        third = (self.menu.second_delivery_date + timedelta(days=2)).isoformat()
        self.assertTrue(self.form(third_delivery_date=third).is_valid())
