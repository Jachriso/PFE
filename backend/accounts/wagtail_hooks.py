"""Back-office (Wagtail): the registered students and their preferences.

Accounts themselves (activate, deactivate, reset a password, make someone an
administrator) are managed in Paramètres > Utilisateurs, the user admin of Wagtail.
"""
from urllib.parse import urlencode

from django.urls import reverse
from django.utils.html import format_html
from wagtail.admin.ui.tables import Column
from wagtail.snippets.models import register_snippet
from wagtail.snippets.views.snippets import IndexView, SnippetViewSet

from ordering.exports import PdfExportMixin, export_filename
from ordering.filters import StudentMonthFilterSet, month_label, parse_month

from .models import StudentProfile


class OrdersLinkColumn(Column):
    """« 3 commandes » as a link to the Commandes list of this student (same month if filtered)."""

    def get_cell_context_data(self, instance, parent_context):
        context = super().get_cell_context_data(instance, parent_context)
        count = instance.orders_count()
        params = {"q": instance.user.email}
        month = parent_context["request"].GET.get("mois", "")
        if parse_month(month):
            params["mois"] = month
        url = f"{reverse('wagtailsnippets_ordering_order:list')}?{urlencode(params)}"
        label = f"{count} commande{'s' if count > 1 else ''}"
        context["value"] = format_html('<a href="{}">{}</a>', url, label)
        return context


class StudentIndexView(PdfExportMixin, IndexView):
    """With the filter « Mois », the totals of each student are those of that month."""

    base_filterset_class = StudentMonthFilterSet

    def get_queryset(self):
        queryset = super().get_queryset().select_related("user", "collection_point")
        self.month = self.request.GET.get("mois", "") if parse_month(self.request.GET.get("mois")) else ""
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        for profile in context.get("object_list") or []:
            profile.totals_month = self.month
        return context

    def to_row_dict(self, item):
        item.totals_month = self.month
        return super().to_row_dict(item)

    def get_filename(self):
        """cabas_etudiants_<month, or else the day of the export>"""
        return export_filename("cabas_etudiants", period=month_label(self.month) if self.month else "")

    def get_pdf_title(self):
        period = month_label(self.month) if self.month else "toutes les semaines"
        return f"Étudiants · {period}"


class StudentProfileViewSet(SnippetViewSet):
    model = StudentProfile
    icon = "group"
    menu_label = "Étudiants"
    menu_order = 40
    add_to_admin_menu = True
    index_view_class = StudentIndexView
    # Recap per student: what they ordered and paid (active orders), and what it cost to prepare.
    list_display = [
        "user", "collection_point", OrdersLinkColumn("orders_count", label="Commandes"), "portions_ordered",
        "paid", "cost", "gap",
    ]
    list_filter = ["diet", "delivery_mode", "collection_point", "onboarding_completed"]
    search_fields = ["user__email", "user__first_name", "user__last_name", "school"]
    list_export = [
        "user", "user.email", "school", "collection_point", "orders_count", "portions_ordered", "paid", "cost", "gap",
    ]
    export_headings = {"user.email": "E-mail"}
    export_filename = "cabas_etudiants"


register_snippet(StudentProfileViewSet)
