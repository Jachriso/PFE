"""« Mois » filter of the back-office lists (Commandes, Étudiants): a month = the orders whose
menu has its first pickup day in that month (same rule as the student's monthly budget,
services.month_spent). The CSV, Excel and PDF exports follow it, as every filter of the list."""
from __future__ import annotations

from datetime import date

import django_filters
from wagtail.admin.filters import WagtailFilterSet

MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
          "novembre", "décembre"]


def month_label(value: str) -> str:
    """« 2026-12 » → « décembre 2026 »."""
    year, month = value.split("-")
    return f"{MONTHS[int(month) - 1]} {year}"


def month_choices() -> list[tuple[str, str]]:
    from .models import WeeklyMenu

    days = WeeklyMenu.objects.exclude(status=WeeklyMenu.Status.DRAFT).dates("delivery_date", "month", order="DESC")
    return [(f"{d:%Y-%m}", month_label(f"{d:%Y-%m}")) for d in days]


def parse_month(value: str | None) -> date | None:
    try:
        year, month = (value or "").split("-")
        return date(int(year), int(month), 1)
    except ValueError:
        return None


def month_lookup(prefix: str, value: str) -> dict:
    """Filter arguments for the orders of a month, e.g. prefix "menu__" on Order."""
    first = parse_month(value)
    if first is None:
        return {}
    return {f"{prefix}delivery_date__year": first.year, f"{prefix}delivery_date__month": first.month}


class OrderMonthFilterSet(WagtailFilterSet):
    mois = django_filters.ChoiceFilter(label="Mois", choices=month_choices, method="filter_month")

    def filter_month(self, queryset, name, value):
        return queryset.filter(**month_lookup("menu__", value))


class StudentMonthFilterSet(WagtailFilterSet):
    """Keeps the students who ordered that month; their totals are for that month (see the view)."""

    mois = django_filters.ChoiceFilter(label="Mois", choices=month_choices, method="filter_month")

    def filter_month(self, queryset, name, value):
        lookup = month_lookup("user__orders__menu__", value)
        return queryset.filter(user__orders__status="confirmed", **lookup).distinct() if lookup else queryset
