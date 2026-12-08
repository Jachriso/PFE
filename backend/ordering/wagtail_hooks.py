"""Back-office (Wagtail) for the team: weekly dashboard, menus, orders, points relais,
reports and ratings."""
from decimal import Decimal

from django.db.models import Avg, Count
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.urls import path, reverse
from django.views import View
from django.views.generic import TemplateView
from wagtail import hooks
from wagtail.admin.menu import MenuItem
from wagtail.admin.ui.components import Component
from wagtail.admin.views.generic import WagtailAdminTemplateMixin
from wagtail.snippets.models import register_snippet
from wagtail.snippets.views.snippets import IndexView, SnippetViewSet, SnippetViewSetGroup

from catalogue.models import Dish, PricingSettings

from .exports import PdfExportMixin, export_filename
from .filters import OrderMonthFilterSet, month_label, parse_month
from .models import CollectionPoint, Issue, Order, Rating, WeeklyMenu
from .services import (
    active_orders,
    admin_summary,
    cancel_menu_orders,
    close_due_menus,
    distribution_csv,
    mark_order_cancelled,
    production_csv,
    production_summary,
)

LOW_RATING = 3.0
MIN_RATINGS_FOR_ALERT = 3


def low_rated_dishes():
    """Dishes under 3/5 with at least 3 ratings (alert asked in the team synthesis)."""
    return (
        Dish.objects.annotate(avg=Avg("ratings__stars"), n=Count("ratings"))
        .filter(n__gte=MIN_RATINGS_FOR_ALERT, avg__lt=LOW_RATING)
        .order_by("avg")
    )


# --- Weekly dashboard ----------------------------------------------------------------------------


class DashboardView(WagtailAdminTemplateMixin, TemplateView):
    template_name = "ordering/admin/dashboard.html"
    page_title = "Tableau de bord de la semaine"
    header_icon = "table"

    def get_breadcrumbs_items(self):
        return self.breadcrumbs_items + [{"url": "", "label": self.page_title}]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        close_due_menus()  # deadline passed: the menu is confirmed, or cancelled and refunded
        menus = WeeklyMenu.objects.select_related("provider").order_by("-week_start")[:20]
        menu_id = self.request.GET.get("menu")
        menu = None
        if menu_id and menu_id.isdigit():
            menu = WeeklyMenu.objects.filter(pk=menu_id).first()
        menu = menu or WeeklyMenu.current() or WeeklyMenu.objects.order_by("-week_start").first()
        summary = production_summary(menu) if menu else None
        if summary:
            # One column per pickup day of the menu (2 or 3).
            days = [slot["number"] for slot in menu.slots]
            for row in summary["dishes"]:
                row["by_day_list"] = [row[f"slot_{n}"] for n in days]
        orders = active_orders(menu) if menu else []
        paid = sum((o.dishes_price for o in orders), Decimal("0"))
        cost = sum((o.preparation_cost for o in orders), Decimal("0"))
        context.update(
            {
                "paid": paid,
                "cost": cost,
                "gap": paid - cost,
                "prices": PricingSettings.load().fixed_prices(),
                "menus": menus,
                "menu": menu,
                "summary": summary,
                "open_issues": Issue.objects.filter(status=Issue.Status.OPEN).select_related("order")[:10],
                "open_issues_count": Issue.objects.filter(status=Issue.Status.OPEN).count(),
                "low_rated": low_rated_dishes()[:10],
            }
        )
        return context


class DashboardExportView(View):
    def get(self, request, pk):
        menu = get_object_or_404(WeeklyMenu, pk=pk)
        kind = request.GET.get("kind", "production")
        summary = production_summary(menu)
        if kind == "distribution":
            content = distribution_csv(summary, include_email=True)
        else:
            content = production_csv(summary)
        response = HttpResponse(content, content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="cabas_{kind}_{menu.week_start:%Y-%m-%d}.csv"'
        return response


@hooks.register("register_admin_urls")
def register_dashboard_urls():
    return [
        path("cabas/tableau-de-bord/", DashboardView.as_view(), name="cabas_dashboard"),
        path("cabas/export/<int:pk>/", DashboardExportView.as_view(), name="cabas_export"),
    ]


@hooks.register("register_admin_menu_item")
def register_dashboard_menu_item():
    return MenuItem("Tableau de bord", reverse("cabas_dashboard"), icon_name="table", order=10)


class WeekSummaryPanel(Component):
    """Panel at the top of the Wagtail home page."""

    order = 10
    template_name = "ordering/admin/home_panel.html"

    def get_context_data(self, parent_context):
        close_due_menus()
        return {
            **admin_summary(),  # the same 4 figures as the administrator's home page in the app
            "dashboard_url": reverse("cabas_dashboard"),
            "orders_url": reverse("wagtailsnippets_ordering_order:list"),
            "menus_url": reverse("wagtailsnippets_ordering_weeklymenu:list"),
            "issues_url": reverse("wagtailsnippets_ordering_issue:list"),
        }


@hooks.register("construct_homepage_panels")
def add_week_summary_panel(request, panels):
    panels.insert(0, WeekSummaryPanel())


@hooks.register("after_create_snippet")
@hooks.register("after_edit_snippet")
def recompute_order_total(request, instance):
    if isinstance(instance, Order):
        # An administrator may change the lines of an order: keep its total right.
        instance.recompute_total()
        # Same rule as in the app: a paid order that is cancelled is marked refunded.
        if instance.status == Order.Status.CANCELLED and (instance.is_paid or not instance.cancel_reason):
            mark_order_cancelled(instance, Order.CancelReason.TEAM)
    if isinstance(instance, WeeklyMenu):
        # A menu saved without any dish proposes the whole catalogue of its caterer.
        instance.fill_with_catalogue()
        # A menu cancelled by hand: its orders are cancelled and the paid ones refunded, as at the deadline.
        if instance.status == WeeklyMenu.Status.CANCELLED:
            reached = instance.dishes_ordered() >= instance.min_dishes
            cancel_menu_orders(instance, Order.CancelReason.TEAM if reached else Order.CancelReason.THRESHOLD)


# --- Snippets --------------------------------------------------------------------------------------


class WeeklyMenuViewSet(SnippetViewSet):
    model = WeeklyMenu
    icon = "calendar-alt"
    menu_label = "Menus de la semaine"
    list_display = [
        "__str__", "provider", "order_deadline", "delivery_date", "second_delivery_date", "third_delivery_date",
        "min_dishes", "status",
    ]
    list_filter = ["status", "provider"]
    ordering = ["-week_start"]


class OrderIndexView(PdfExportMixin, IndexView):
    base_filterset_class = OrderMonthFilterSet

    def get_queryset(self):
        return super().get_queryset().select_related("student", "menu__provider", "collection_point").prefetch_related(
            "lines"
        )

    def get_student(self):
        """The student searched for (link « X commandes » of the Étudiants list), if the search is one e-mail."""
        from accounts.models import User

        q = self.request.GET.get("q", "").strip()
        return User.objects.filter(email__iexact=q).first() if q and "@" in q else None

    def get_filename(self):
        """cabas_commandes[_Prénom-NOM]_<week or month, or else the day of the export>"""
        parts, period = [], ""
        student = self.get_student()
        if student:
            parts.append(f"{student.first_name} {student.last_name.upper()}".strip() or student.email.split("@")[0])
        menu_id = self.request.GET.get("menu", "")
        if menu_id.isdigit():
            menu = WeeklyMenu.objects.filter(pk=menu_id).first()
            if menu:
                period = f"semaine du {menu.week_start:%d-%m-%Y}"
        month = self.request.GET.get("mois", "")
        if parse_month(month):
            period = f"{period} {month_label(month)}".strip()
        return export_filename("cabas_commandes", *parts, period=period)

    def get_pdf_title(self):
        menu_id = self.request.GET.get("menu", "")
        menu = WeeklyMenu.objects.filter(pk=menu_id).first() if menu_id.isdigit() else None
        if menu:
            return f"Commandes · {menu}"
        month = self.request.GET.get("mois", "")
        return f"Commandes · {month_label(month)}" if parse_month(month) else "Commandes · toutes les semaines"


class OrderViewSet(SnippetViewSet):
    """All the orders: pickup days, caterer, what the student paid and what it costs to prepare.
    Filter « menu » = one week, « mois » = one month; the exports (CSV, Excel, PDF) follow the filters."""

    model = Order
    icon = "clipboard-list"
    menu_label = "Commandes"
    index_view_class = OrderIndexView
    list_display = [
        "__str__", "week", "caterer", "pickup_days", "collection_point", "portions", "paid", "cost", "gap",
        "payment_status",
    ]
    list_filter = ["menu", "status", "payment_status", "collection_point"]
    list_per_page = 50
    search_fields = ["student__email", "student__first_name", "student__last_name", "pickup_code"]
    list_export = [
        "id", "student", "week", "caterer", "pickup_days", "collection_point", "content", "portions",
        "paid", "cost", "gap", "get_payment_status_display", "get_status_display",
    ]
    export_headings = {
        "id": "N°", "student": "Étudiant", "portions": "Portions",
        "get_payment_status_display": "Paiement", "get_status_display": "Statut",
    }
    export_filename = "cabas_commandes"


class CollectionPointViewSet(SnippetViewSet):
    model = CollectionPoint
    icon = "thumbtack"
    menu_label = "Points relais"
    list_display = ["name", "kind", "address", "postal_code", "city", "has_fridge", "is_active"]
    list_filter = ["is_active", "kind", "has_fridge", "city"]


class IssueViewSet(SnippetViewSet):
    model = Issue
    icon = "warning"
    menu_label = "Signalements"
    list_display = ["__str__", "category", "status", "created_at"]
    list_filter = ["status", "category"]


class RatingViewSet(SnippetViewSet):
    model = Rating
    icon = "comment"
    menu_label = "Notes"
    list_display = ["dish", "student", "stars", "comment", "updated_at"]
    list_filter = ["stars", "dish"]


class OrderingGroup(SnippetViewSetGroup):
    menu_label = "Commandes"
    menu_icon = "clipboard-list"
    menu_order = 20
    items = (WeeklyMenuViewSet, OrderViewSet, CollectionPointViewSet, IssueViewSet, RatingViewSet)


register_snippet(OrderingGroup)
