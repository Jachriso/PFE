"""Business rules of the weekly order, shared by the API, the back-office and the tests."""
from __future__ import annotations

import csv
import io
import secrets
import uuid
from collections import defaultdict
from datetime import date
from decimal import Decimal

from django.conf import settings
from django.db import OperationalError, transaction
from django.db.models import Case, F, Sum, Value, When
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from accounts.models import StudentProfile, get_profile
from catalogue.models import PORTIONS_PER_DISH, diet_allows

from .models import (
    MAX_DISHES_PER_WEEK,
    CollectionPoint,
    DeliveryMode,
    Issue,
    LineStatus,
    MenuItem,
    Order,
    OrderLine,
    WeeklyMenu,
)

# Pickup code given to the student after the payment: 6 characters, without the look-alikes
# 0/O and 1/I, so that it can be read aloud at the point relais.
PICKUP_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
PICKUP_CODE_LENGTH = 6


@transaction.atomic
def place_order(
    *,
    student,
    menu: WeeklyMenu,
    lines: list[dict],
    delivery_mode: str,
    collection_point: CollectionPoint | None = None,
    delivery_address: str = "",
    student_note: str = "",
) -> tuple[Order, bool]:
    """Create the order of the week, or replace it while it is not paid yet.

    Each line: {"menu_item_id", "quantity" (dishes of 5 portions), "slot" (pickup day 1, 2 or 3,
    default 1)}. Returns (order, created). Raises ValidationError with a message for the student.
    The API pays the order right after (see checkout): a paid order is not replaced.
    """
    if not menu.is_open:
        raise ValidationError("Les commandes sont fermées pour cette semaine.")

    slots = {slot["number"] for slot in menu.slots}
    wanted_by_slot: dict[tuple[int, int], int] = defaultdict(int)
    for line in lines:
        quantity, slot = int(line["quantity"]), int(line.get("slot") or 1)
        if quantity <= 0:
            continue
        if slot not in slots:
            raise ValidationError("Ce jour de retrait n'existe pas cette semaine.")
        wanted_by_slot[(int(line["menu_item_id"]), slot)] += quantity
    if not wanted_by_slot:
        raise ValidationError("Choisissez au moins un plat.")
    if sum(wanted_by_slot.values()) > MAX_DISHES_PER_WEEK:
        raise ValidationError(
            f"{MAX_DISHES_PER_WEEK} plats au maximum par semaine "
            f"({MAX_DISHES_PER_WEEK * PORTIONS_PER_DISH} repas)."
        )
    wanted: dict[int, int] = defaultdict(int)  # dishes per menu item, all slots together
    for (item_id, _slot), quantity in wanted_by_slot.items():
        wanted[item_id] += quantity

    items = {
        item.id: item
        for item in MenuItem.objects.filter(menu=menu, id__in=wanted)
        .select_related("dish")
        .prefetch_related("dish__allergens")
    }
    if set(wanted) - set(items):
        raise ValidationError("Un des plats choisis n'est pas au menu de cette semaine.")

    profile = get_profile(student)
    allergen_ids = set(profile.allergens.values_list("id", flat=True))
    existing = (
        Order.objects.select_for_update()
        .filter(student=student, menu=menu, status=Order.Status.CONFIRMED)
        .first()
    )

    for item_id, quantity in wanted.items():
        item = items[item_id]
        dish = item.dish
        if not dish.is_active:
            raise ValidationError(f"« {dish} » n'est plus disponible.")
        if not diet_allows(dish, profile.diet):
            raise ValidationError(f"« {dish} » ne correspond pas à votre régime.")
        declared = [a.name.lower() for a in dish.allergens.all() if a.id in allergen_ids]
        if declared:
            raise ValidationError(
                f"« {dish} » contient un allergène que vous avez déclaré : {', '.join(declared)}."
            )
        remaining = item.remaining_dishes(exclude_order=existing)
        if remaining is not None and quantity > remaining:
            raise ValidationError(f"Il ne reste que {remaining} plat(s) de « {dish} ».")

    if delivery_mode == DeliveryMode.PICKUP:
        if collection_point is None or not collection_point.is_active:
            raise ValidationError("Choisissez un point relais.")
        served = {point.id for point in menu.collection_points.all()}
        if served and collection_point.id not in served:
            raise ValidationError(f"Le traiteur ne livre pas « {collection_point} » cette semaine.")
        address, fee = "", Decimal("0")
    elif delivery_mode == DeliveryMode.HOME:
        if not menu.home_delivery_enabled:
            raise ValidationError("La livraison à domicile n'est pas proposée cette semaine.")
        address = (delivery_address or "").strip() or profile.full_address
        if not address:
            raise ValidationError("Indiquez une adresse de livraison.")
        collection_point, fee = None, menu.home_delivery_fee
    else:
        raise ValidationError("Mode de remise inconnu.")

    # Checked last, after the rules above: a paid order is cancelled (refunded), not changed.
    if existing is not None and existing.is_paid:
        raise ValidationError(
            "Vous avez déjà payé une commande pour cette semaine. Annulez-la pour en passer une autre."
        )

    order = existing or Order(student=student, menu=menu)
    created = existing is None
    order.delivery_mode = delivery_mode
    order.collection_point = collection_point
    order.delivery_address = address
    order.delivery_fee = fee
    order.student_note = (student_note or "").strip()[:300]
    order.save()

    OrderLine.objects.filter(order=order).delete()
    for (item_id, slot), quantity in sorted(wanted_by_slot.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        item = items[item_id]
        OrderLine.objects.create(
            order=order,
            menu_item=item,
            dish=item.dish,
            dish_name=item.dish.name,
            unit_price=item.unit_price,
            cost_price=item.cost_price,
            quantity=quantity,
            slot=slot,
        )
    order.recompute_total()
    return order, created


# --- Demo payment --------------------------------------------------------------------------------


def new_pickup_code(menu: WeeklyMenu) -> str:
    """A code that no other order of the menu has (checked before saving, the database
    constraint unique_pickup_code_per_menu is the safety net)."""
    for _ in range(50):
        code = "".join(secrets.choice(PICKUP_CODE_ALPHABET) for _ in range(PICKUP_CODE_LENGTH))
        if not Order.objects.filter(menu=menu, pickup_code=code).exists():
            return code
    raise ValidationError("Le code de retrait n'a pas pu être créé, réessayez.")


def pay_order_demo(order: Order) -> Order:
    """DEMO payment: marks the order as paid and gives it a pickup code.

    Nothing is charged and no payment service is called. The card form of the app is checked
    in the browser only: no card number, date or security code is sent to this server, so none
    can be stored or logged. With a real provider (Stripe), this function becomes the webhook
    that confirms the payment.
    """
    if order.status != Order.Status.CONFIRMED:
        raise ValidationError("Cette commande est annulée : elle ne peut pas être payée.")
    if order.is_paid:
        return order
    order.payment_status = Order.PaymentStatus.PAID
    order.payment_reference = f"DEMO-{uuid.uuid4().hex[:12].upper()}"
    order.paid_at = timezone.now()
    if not order.pickup_code:
        order.pickup_code = new_pickup_code(order.menu)
    order.save(update_fields=["payment_status", "payment_reference", "paid_at", "pickup_code", "updated_at"])
    return order


@transaction.atomic
def checkout(**order_fields) -> tuple[Order, bool]:
    """What the API does when the student pays: place the order, then pay it (demo), in one
    transaction. Same arguments and result as place_order."""
    order, created = place_order(**order_fields)
    pay_order_demo(order)
    return order, created


# --- Closing the orders of a menu ----------------------------------------------------------------


def cancel_menu_orders(menu: WeeklyMenu, reason: str = Order.CancelReason.THRESHOLD) -> int:
    """Cancel every active order of a menu; the paid ones are marked refunded. One query:
    the refund is decided in the same UPDATE as the cancellation."""
    return Order.objects.filter(menu=menu, status=Order.Status.CONFIRMED).update(
        status=Order.Status.CANCELLED,
        cancel_reason=reason,
        payment_status=Case(
            When(payment_status=Order.PaymentStatus.PAID, then=Value(Order.PaymentStatus.REFUNDED)),
            default=F("payment_status"),
        ),
        updated_at=timezone.now(),  # .update() does not touch auto_now fields
    )


@transaction.atomic
def close_menu(menu: WeeklyMenu) -> str:
    """At the deadline: send the orders to the caterer if the threshold is reached, else cancel
    them and refund the payments.

    Only a published menu is closed, and only once (two requests may try at the same time).
    Returns the status of the menu after the call ("sent" or "cancelled" when it was closed).
    """
    reached = menu.dishes_ordered() >= menu.min_dishes
    new_status = WeeklyMenu.Status.SENT if reached else WeeklyMenu.Status.CANCELLED
    closed = WeeklyMenu.objects.filter(pk=menu.pk, status=WeeklyMenu.Status.PUBLISHED).update(
        status=new_status, updated_at=timezone.now()
    )
    if not closed:  # already closed by another request, or not published
        menu.refresh_from_db(fields=["status"])
        return menu.status
    menu.status = new_status
    if not reached:
        cancel_menu_orders(menu, Order.CancelReason.THRESHOLD)
    return menu.status


def close_due_menus() -> int:
    """Close the published menus whose deadline has passed. Called when a page is read
    (menu of the week, orders, caterer space, dashboard), so that the threshold is applied
    without a scheduled task. `manage.py close_menus` does the same from a cron job."""
    closed = 0
    for menu in WeeklyMenu.objects.filter(status=WeeklyMenu.Status.PUBLISHED, order_deadline__lte=timezone.now()):
        try:
            close_menu(menu)
            closed += 1
        except OperationalError:
            # SQLite: another request is closing this menu right now. It will be done.
            continue
    return closed


def cancel_order(order: Order, reason: str = Order.CancelReason.STUDENT) -> Order:
    """Cancel an order before the deadline. A paid order is marked refunded (demo: no money moved)."""
    if order.status == Order.Status.CANCELLED:
        return order
    if not order.menu.is_open:
        raise ValidationError("La date limite est passée : la commande ne peut plus être annulée.")
    return mark_order_cancelled(order, reason)


def mark_order_cancelled(order: Order, reason: str) -> Order:
    """Cancellation without the deadline rule (used by cancel_order and by the back-office)."""
    order.status = Order.Status.CANCELLED
    order.cancel_reason = order.cancel_reason or reason
    if order.is_paid:
        order.payment_status = Order.PaymentStatus.REFUNDED
    order.save(update_fields=["status", "cancel_reason", "payment_status", "updated_at"])
    return order


# --- Budget ----------------------------------------------------------------------------------------


def month_spent(student, day: date) -> Decimal:
    """What the student paid for the dishes picked up in the month of `day` (first pickup day
    of each menu), cancelled orders excluded. Compared with settings.CABAS_MONTHLY_BUDGET."""
    total = Order.objects.filter(
        student=student,
        status=Order.Status.CONFIRMED,
        payment_status=Order.PaymentStatus.PAID,
        menu__delivery_date__year=day.year,
        menu__delivery_date__month=day.month,
    ).aggregate(total=Sum("total"))["total"]
    return total or Decimal("0")


def monthly_budget() -> Decimal:
    return Decimal(str(settings.CABAS_MONTHLY_BUDGET))


# --- Caterer: ready, handed over -----------------------------------------------------------------


def require_confirmed_menu(menu: WeeklyMenu) -> None:
    if menu.status != WeeklyMenu.Status.SENT:
        raise ValidationError(
            "Ce menu n'est pas confirmé : les plats se préparent une fois le seuil atteint, après la date limite."
        )


def mark_ready(menu: WeeklyMenu, *, dish_id: int, slot: int, collection_point_id: int | None = None) -> int:
    """The caterer finished cooking a dish for a pickup day: every order line of that dish and
    day becomes "ready" (for one point relais only if given). Returns the number of lines."""
    require_confirmed_menu(menu)
    lines = OrderLine.objects.filter(
        order__menu=menu, order__status=Order.Status.CONFIRMED, dish_id=dish_id, slot=slot, ready_at__isnull=True
    )
    if collection_point_id is not None:
        lines = lines.filter(order__collection_point_id=collection_point_id)
    return lines.update(ready_at=timezone.now())


def set_line_status(line: OrderLine, status: str) -> OrderLine:
    """The caterer moves one dish of an order: ready, then handed over to the student.
    "confirmed" goes back to "to prepare" (wrong click)."""
    require_confirmed_menu(line.order.menu)
    now = timezone.now()
    if status == LineStatus.READY:
        line.ready_at, line.picked_up_at = line.ready_at or now, None
    elif status == LineStatus.PICKED_UP:
        if not line.ready_at:
            raise ValidationError("Marquez d'abord ce plat « prêt », puis « remis ».")
        line.picked_up_at = line.picked_up_at or now
    elif status == LineStatus.CONFIRMED:
        line.ready_at, line.picked_up_at = None, None
    else:
        raise ValidationError("Statut inconnu.")
    line.save(update_fields=["ready_at", "picked_up_at"])
    return line


# --- Grouped order for the provider ----------------------------------------------------------

HOME_LABEL = "Livraison à domicile"


def active_orders(menu: WeeklyMenu) -> list[Order]:
    """The orders the caterer prepares: the active ones, sorted by point relais then student."""
    return list(
        Order.objects.filter(menu=menu, status=Order.Status.CONFIRMED)
        .select_related("student", "student__student_profile", "collection_point")
        .prefetch_related("lines")
        .order_by("collection_point__name", "student__last_name", "student__email")
    )


def production_summary(menu: WeeklyMenu) -> dict:
    """Everything the caterer needs: dishes (of 5 portions) per dish, split by point relais
    and by pickup day, and the distribution list (who receives what, where, when)."""
    orders = active_orders(menu)
    points = {o.collection_point_id: o.collection_point for o in orders if o.collection_point_id}
    point_list = sorted(points.values(), key=lambda p: p.name)

    def dish_row(dish_id, dish_name, unit_price) -> dict:
        return {
            "dish_id": dish_id,
            "dish_name": dish_name,
            "unit_price": unit_price,
            "total_dishes": 0,
            "total_portions": 0,
            "slot_1": 0,
            "slot_2": 0,
            "slot_3": 0,
            "by_point": {p.id: 0 for p in point_list},
            "home": 0,
        }

    dishes: dict[int, dict] = {}
    for item in menu.items.select_related("dish"):
        dishes[item.dish_id] = dish_row(item.dish_id, item.dish.name, item.cost_price)  # price paid to the caterer

    groups: dict[int | None, list] = defaultdict(list)  # key: collection point id, None = home
    for order in orders:
        content = []
        for line in order.lines.all():
            row = dishes.get(line.dish_id)
            if row is None:
                row = dishes[line.dish_id] = dish_row(line.dish_id, line.dish_name, line.cost_price)
            row["total_dishes"] += line.quantity
            row["total_portions"] += line.portions
            row[f"slot_{line.slot}"] += line.quantity
            if order.collection_point_id:
                row["by_point"][order.collection_point_id] += line.quantity
            else:
                row["home"] += line.quantity
            content.append(f"{line.quantity} × {line.dish_name} (jour {line.slot})")
        profile = getattr(order.student, "student_profile", None)
        groups[order.collection_point_id].append(
            {
                "order_id": order.id,
                "student": order.student.get_full_name() or order.student.email,
                "email": order.student.email,
                "phone": profile.phone if profile else "",
                "address": order.delivery_address,
                "content": ", ".join(content),
                "dishes": order.dishes,
                "portions": order.portions,
                "total": order.total,
                "payment_status": order.get_payment_status_display(),
                "pickup_code": order.pickup_code,
            }
        )

    dish_rows = sorted(dishes.values(), key=lambda d: (-d["total_dishes"], d["dish_name"]))
    for row in dish_rows:
        row["by_point_list"] = [row["by_point"][p.id] for p in point_list]
    return {
        "menu": menu,
        "points": [
            {
                "id": p.id,
                "name": p.name,
                "address": p.full_address,
                "orders": len(groups.get(p.id, [])),
                "dishes": sum(o["dishes"] for o in groups.get(p.id, [])),
                "portions": sum(o["portions"] for o in groups.get(p.id, [])),
            }
            for p in point_list
        ],
        "dishes": dish_rows,
        "home_orders": len(groups.get(None, [])),
        "home_dishes": sum(o["dishes"] for o in groups.get(None, [])),
        "home_portions": sum(o["portions"] for o in groups.get(None, [])),
        "orders_count": len(orders),
        "dishes_total": sum(d["total_dishes"] for d in dish_rows),
        "portions_total": sum(d["total_portions"] for d in dish_rows),
        "min_dishes": menu.min_dishes,
        "has_threshold": menu.has_threshold,
        "threshold_reached": sum(d["total_dishes"] for d in dish_rows) >= menu.min_dishes,
        "revenue_total": sum((o.total for o in orders), Decimal("0")),
        "cost_total": sum((o.cost_total for o in orders), Decimal("0")),
        "margin_total": sum((o.margin for o in orders), Decimal("0")),
        "distribution": [
            {"group": p.name, "orders": groups[p.id]} for p in point_list if groups.get(p.id)
        ] + ([{"group": HOME_LABEL, "orders": groups[None]}] if groups.get(None) else []),
    }


def _csv_response_text(rows: list[list]) -> str:
    # ";" and a BOM so that Excel (French settings) opens the file with the accents right.
    buffer = io.StringIO()
    buffer.write("﻿")
    writer = csv.writer(buffer, delimiter=";")
    writer.writerows(rows)
    return buffer.getvalue()


def production_csv(summary: dict) -> str:
    point_names = [p["name"] for p in summary["points"]]
    # One column per pickup day of the menu: 2, or 3 when the menu has a third day.
    days = [1, 2, 3] if summary["menu"].third_delivery_date else [1, 2]
    rows = [["Plat", "Prix payé au traiteur (€)", "Plats", "Portions", *[f"Créneau {n}" for n in days], *point_names, HOME_LABEL]]
    for d in summary["dishes"]:
        if d["total_dishes"]:
            rows.append(
                [d["dish_name"], str(d["unit_price"]).replace(".", ","), d["total_dishes"], d["total_portions"],
                 *[d[f"slot_{n}"] for n in days], *d["by_point_list"], d["home"]]
            )
    rows.append(["TOTAL", "", summary["dishes_total"], summary["portions_total"],
                 *[sum(d[f"slot_{n}"] for d in summary["dishes"]) for n in days],
                 *[p["dishes"] for p in summary["points"]], summary["home_dishes"]])
    return _csv_response_text(rows)


def distribution_csv(summary: dict, include_email: bool = False) -> str:
    """Who receives what, where. The e-mail is only exported for the team, not for the provider."""
    header = ["Remise", "Commande", "Étudiant", "Téléphone", "Adresse", "Plats", "Nombre de plats", "Total (€)",
              "Paiement", "Code de retrait"]
    if include_email:
        header.insert(3, "E-mail")
    rows = [header]
    for group in summary["distribution"]:
        for o in group["orders"]:
            row = [group["group"], o["order_id"], o["student"], o["phone"], o["address"], o["content"],
                   o["dishes"], str(o["total"]).replace(".", ","), o["payment_status"], o["pickup_code"]]
            if include_email:
                row.insert(3, o["email"])
            rows.append(row)
    return _csv_response_text(rows)


# --- Team: recap of the orders and of the money ------------------------------------------------------


def _money(value) -> str:
    return f"{value:.2f}".replace(".", ",")


def orders_recap(menu: WeeklyMenu) -> list[dict]:
    """One row per order of the week: who, which caterer, where and when, what the student paid,
    what the dishes cost (paid to the caterer) and the difference for Cabas."""
    orders = (
        Order.objects.filter(menu=menu)
        .select_related("student", "student__student_profile", "collection_point", "menu__provider")
        .prefetch_related("lines")
        .order_by("status", "collection_point__name", "student__last_name", "student__email")
    )
    rows = []
    for order in orders:
        lines = list(order.lines.all())
        days = sorted({line.slot for line in lines})
        profile = getattr(order.student, "student_profile", None)
        rows.append(
            {
                "order": order,
                "order_id": order.id,
                "status": order.get_status_display(),
                "student": order.student.get_full_name() or order.student.email,
                "email": order.student.email,
                "school": profile.school if profile else "",
                "provider": menu.provider.name,
                "point": order.collection_point.name if order.collection_point else HOME_LABEL,
                "pickup_dates": ", ".join(f"{menu.slot_date(n):%d/%m}" for n in days),
                "content": ", ".join(
                    f"{line.quantity} × {line.dish_name} ({menu.slot_date(line.slot):%d/%m})" for line in lines
                ),
                "dishes": order.dishes,
                "paid": order.total,
                "payment_status": order.get_payment_status_display(),
                "cost": order.cost_total,
                "margin": order.margin,
            }
        )
    return rows


def orders_recap_csv(menu: WeeklyMenu) -> str:
    rows = [["Commande", "Statut", "Étudiant", "E-mail", "École", "Traiteur", "Point relais", "Jours de retrait",
             "Plats commandés", "Nombre de plats", "Payé par l'étudiant (€)", "Paiement", "Payé au traiteur (€)",
             "Différence pour Cabas (€)"]]
    for r in orders_recap(menu):
        rows.append([r["order_id"], r["status"], r["student"], r["email"], r["school"], r["provider"], r["point"],
                     r["pickup_dates"], r["content"], r["dishes"], _money(r["paid"]), r["payment_status"],
                     _money(r["cost"]), _money(r["margin"])])
    confirmed = [r for r in orders_recap(menu) if r["order"].status == Order.Status.CONFIRMED]
    rows.append(["TOTAL (commandes actives)", "", "", "", "", "", "", "", "", sum(r["dishes"] for r in confirmed),
                 _money(sum((r["paid"] for r in confirmed), Decimal("0"))), "",
                 _money(sum((r["cost"] for r in confirmed), Decimal("0"))),
                 _money(sum((r["margin"] for r in confirmed), Decimal("0")))])
    return _csv_response_text(rows)


def students_recap() -> list[dict]:
    """One row per student who ordered: active orders of all weeks, what they paid and cost."""
    by_student: dict[int, dict] = {}
    orders = (
        Order.objects.filter(status=Order.Status.CONFIRMED)
        .select_related("student", "student__student_profile", "menu")
        .prefetch_related("lines")
        .order_by("menu__week_start")
    )
    for order in orders:
        student = order.student
        profile = getattr(student, "student_profile", None)
        row = by_student.setdefault(student.id, {
            "student": student.get_full_name() or student.email,
            "email": student.email,
            "school": profile.school if profile else "",
            "orders": 0, "dishes": 0,
            "paid": Decimal("0"), "cost": Decimal("0"), "margin": Decimal("0"),
            "last_week": None,
        })
        row["orders"] += 1
        row["dishes"] += order.dishes
        row["paid"] += order.total
        row["cost"] += order.cost_total
        row["margin"] += order.margin
        row["last_week"] = order.menu.week_start
    return sorted(by_student.values(), key=lambda r: (-r["dishes"], r["student"]))


def students_recap_csv() -> str:
    rows = [["Étudiant", "E-mail", "École", "Commandes", "Plats", "Payé par l'étudiant (€)",
             "Payé au traiteur (€)", "Différence pour Cabas (€)", "Dernière semaine commandée"]]
    for r in students_recap():
        rows.append([r["student"], r["email"], r["school"], r["orders"], r["dishes"], _money(r["paid"]),
                     _money(r["cost"]), _money(r["margin"]), f"{r['last_week']:%d/%m/%Y}" if r["last_week"] else ""])
    return _csv_response_text(rows)


# --- Caterer: what to prepare, day by day ----------------------------------------------------------


def pickup_schedule(menu: WeeklyMenu) -> dict:
    """The orders received by the caterer, the way they are prepared and handed over:
    pickup day → point relais → dishes to cook (and how many are ready) + the handover list
    (student, pickup code, dishes with their step)."""
    orders = active_orders(menu)
    days = []
    for slot in menu.slots:
        number = slot["number"]
        by_point: dict[int | None, dict] = {}
        for order in orders:
            lines = [line for line in order.lines.all() if line.slot == number]
            if not lines:
                continue
            point = order.collection_point
            group = by_point.setdefault(
                order.collection_point_id,
                {
                    "point_id": order.collection_point_id,
                    "name": point.name if point else HOME_LABEL,
                    "address": point.full_address if point else "",
                    "dishes": {},
                    "orders": [],
                },
            )
            profile = getattr(order.student, "student_profile", None)
            handover = {
                "order_id": order.id,
                "student": order.student.get_full_name() or order.student.email,
                "phone": profile.phone if profile else "",
                "address": order.delivery_address,
                "pickup_code": order.pickup_code,
                "payment_status": order.get_payment_status_display(),
                "lines": [],
            }
            for line in lines:
                dish = group["dishes"].setdefault(
                    line.dish_id,
                    {"dish_id": line.dish_id, "dish_name": line.dish_name, "quantity": 0, "ready": 0, "picked_up": 0},
                )
                dish["quantity"] += line.quantity  # a line of 2 dishes counts for 2
                dish["ready"] += line.quantity if line.ready_at else 0
                dish["picked_up"] += line.quantity if line.picked_up_at else 0
                handover["lines"].append(
                    {
                        "line_id": line.id,
                        "dish_id": line.dish_id,
                        "dish_name": line.dish_name,
                        "quantity": line.quantity,
                        "step": line.step_in(menu),
                        "ready_at": line.ready_at,
                        "picked_up_at": line.picked_up_at,
                    }
                )
            group["orders"].append(handover)
        points = []
        for group in sorted(by_point.values(), key=lambda g: (g["point_id"] is None, g["name"])):
            group["dishes"] = sorted(group["dishes"].values(), key=lambda d: d["dish_name"])
            points.append(group)
        all_dishes = [dish for group in points for dish in group["dishes"]]
        days.append(
            {
                "slot": number,
                "date": slot["date"],
                "window": slot["window"],
                "dishes_total": sum(d["quantity"] for d in all_dishes),
                "ready_total": sum(d["ready"] for d in all_dishes),
                "picked_up_total": sum(d["picked_up"] for d in all_dishes),
                "points": points,
            }
        )
    return {
        "menu": menu,
        "can_update": menu.status == WeeklyMenu.Status.SENT,
        "orders_count": len(orders),
        "dishes_total": sum(day["dishes_total"] for day in days),
        "days": days,
    }


# --- Team: key figures ------------------------------------------------------------------------------


def students_count() -> int:
    """Students who filled in their profile (team and caterer accounts are not students)."""
    return StudentProfile.objects.filter(
        onboarding_completed=True, user__is_staff=False, user__is_superuser=False, user__providers__isnull=True
    ).count()


def admin_summary() -> dict:
    """The few figures the team needs at a glance (app home of the administrator, Wagtail home panel)."""
    menu = WeeklyMenu.current()
    orders = Order.objects.filter(menu=menu, status=Order.Status.CONFIRMED) if menu else Order.objects.none()
    return {
        "menu": menu,
        "orders_count": orders.count(),
        "dishes_ordered": menu.dishes_ordered() if menu else 0,
        "min_dishes": menu.min_dishes if menu else 0,
        "revenue_total": orders.aggregate(total=Sum("total"))["total"] or Decimal("0"),
        "cost_total": sum((o.cost_total for o in orders.prefetch_related("lines")), Decimal("0")),
        "margin_total": sum((o.margin for o in orders.prefetch_related("lines")), Decimal("0")),
        "students_count": students_count(),
        "open_issues_count": Issue.objects.filter(status=Issue.Status.OPEN).count(),
        "menus_to_publish": WeeklyMenu.objects.filter(status=WeeklyMenu.Status.DRAFT).count(),
    }
