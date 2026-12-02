"""Business rules of the weekly order, shared by the API, the back-office and the tests."""
from __future__ import annotations

import csv
import io
from collections import defaultdict
from decimal import Decimal

from django.db import transaction
from rest_framework.exceptions import ValidationError

from accounts.models import get_profile
from catalogue.models import diet_allows

from .models import (
    MAX_PORTIONS_PER_ORDER,
    CollectionPoint,
    DeliveryMode,
    MenuItem,
    Order,
    OrderLine,
    WeeklyMenu,
)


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
    """Create the order of the week, or replace it if the student already ordered.

    Returns (order, created). Raises ValidationError with a message for the student.
    """
    if not menu.is_open:
        raise ValidationError("Les commandes sont fermées pour cette semaine.")

    wanted: dict[int, int] = defaultdict(int)
    for line in lines:
        if int(line["quantity"]) > 0:
            wanted[int(line["menu_item_id"])] += int(line["quantity"])
    if not wanted:
        raise ValidationError("Choisissez au moins un plat.")
    if sum(wanted.values()) > MAX_PORTIONS_PER_ORDER:
        raise ValidationError(f"{MAX_PORTIONS_PER_ORDER} portions au maximum par semaine.")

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
        remaining = item.remaining_portions(exclude_order=existing)
        if remaining is not None and quantity > remaining:
            raise ValidationError(f"Il ne reste que {remaining} portion(s) de « {dish} ».")

    if delivery_mode == DeliveryMode.PICKUP:
        if collection_point is None or not collection_point.is_active:
            raise ValidationError("Choisissez un point de collecte.")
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

    order = existing or Order(student=student, menu=menu)
    created = existing is None
    order.delivery_mode = delivery_mode
    order.collection_point = collection_point
    order.delivery_address = address
    order.delivery_fee = fee
    order.student_note = (student_note or "").strip()[:300]
    order.save()

    OrderLine.objects.filter(order=order).delete()
    for item_id, quantity in wanted.items():
        item = items[item_id]
        OrderLine.objects.create(
            order=order,
            menu_item=item,
            dish=item.dish,
            dish_name=item.dish.name,
            unit_price=item.unit_price,
            quantity=quantity,
        )
    order.recompute_total()
    return order, created


def cancel_order(order: Order) -> Order:
    if order.status == Order.Status.CANCELLED:
        return order
    if not order.menu.is_open:
        raise ValidationError("La date limite est passée : la commande ne peut plus être annulée.")
    order.status = Order.Status.CANCELLED
    order.save(update_fields=["status", "updated_at"])
    return order


# --- Grouped order for the provider ----------------------------------------------------------

HOME_LABEL = "Livraison à domicile"


def production_summary(menu: WeeklyMenu) -> dict:
    """Everything the provider needs: portions per dish, split by collection point,
    and the distribution list (who receives what, where)."""
    orders = list(
        Order.objects.filter(menu=menu, status=Order.Status.CONFIRMED)
        .select_related("student", "student__student_profile", "collection_point")
        .prefetch_related("lines")
        .order_by("collection_point__name", "student__last_name", "student__email")
    )
    points = {o.collection_point_id: o.collection_point for o in orders if o.collection_point_id}
    point_list = sorted(points.values(), key=lambda p: p.name)

    dishes: dict[int, dict] = {}
    for item in menu.items.select_related("dish"):
        dishes[item.dish_id] = {
            "dish_id": item.dish_id,
            "dish_name": item.dish.name,
            "unit_price": item.unit_price,
            "total_portions": 0,
            "by_point": {p.id: 0 for p in point_list},
            "home": 0,
        }

    groups: dict[int | None, list] = defaultdict(list)  # key: collection point id, None = home
    for order in orders:
        content = []
        for line in order.lines.all():
            row = dishes.setdefault(
                line.dish_id,
                {
                    "dish_id": line.dish_id,
                    "dish_name": line.dish_name,
                    "unit_price": line.unit_price,
                    "total_portions": 0,
                    "by_point": {p.id: 0 for p in point_list},
                    "home": 0,
                },
            )
            row["total_portions"] += line.quantity
            if order.collection_point_id:
                row["by_point"][order.collection_point_id] += line.quantity
            else:
                row["home"] += line.quantity
            content.append(f"{line.quantity} × {line.dish_name}")
        profile = getattr(order.student, "student_profile", None)
        groups[order.collection_point_id].append(
            {
                "order_id": order.id,
                "student": order.student.get_full_name() or order.student.email,
                "email": order.student.email,
                "phone": profile.phone if profile else "",
                "address": order.delivery_address,
                "content": ", ".join(content),
                "portions": sum(line.quantity for line in order.lines.all()),
                "total": order.total,
                "payment_status": order.get_payment_status_display(),
            }
        )

    dish_rows = sorted(dishes.values(), key=lambda d: (-d["total_portions"], d["dish_name"]))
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
                "portions": sum(o["portions"] for o in groups.get(p.id, [])),
            }
            for p in point_list
        ],
        "dishes": dish_rows,
        "home_orders": len(groups.get(None, [])),
        "home_portions": sum(o["portions"] for o in groups.get(None, [])),
        "orders_count": len(orders),
        "portions_total": sum(d["total_portions"] for d in dish_rows),
        "revenue_total": sum((o.total for o in orders), Decimal("0")),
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
    rows = [["Plat", "Prix unitaire (€)", "Total portions", *point_names, HOME_LABEL]]
    for d in summary["dishes"]:
        if d["total_portions"]:
            rows.append(
                [d["dish_name"], str(d["unit_price"]).replace(".", ","), d["total_portions"],
                 *d["by_point_list"], d["home"]]
            )
    rows.append(["TOTAL", "", summary["portions_total"], *[p["portions"] for p in summary["points"]],
                 summary["home_portions"]])
    return _csv_response_text(rows)


def distribution_csv(summary: dict, include_email: bool = False) -> str:
    """Who receives what, where. The e-mail is only exported for the team, not for the provider."""
    header = ["Remise", "Commande", "Étudiant", "Téléphone", "Adresse", "Plats", "Portions", "Total (€)", "Paiement"]
    if include_email:
        header.insert(3, "E-mail")
    rows = [header]
    for group in summary["distribution"]:
        for o in group["orders"]:
            row = [group["group"], o["order_id"], o["student"], o["phone"], o["address"], o["content"],
                   o["portions"], str(o["total"]).replace(".", ","), o["payment_status"]]
            if include_email:
                row.insert(3, o["email"])
            rows.append(row)
    return _csv_response_text(rows)
