"""Back-office (Wagtail): the registered students and their preferences.

Accounts themselves (activate, deactivate, reset a password, make someone an
administrator) are managed in Paramètres > Utilisateurs, the user admin of Wagtail.
"""
from wagtail.snippets.models import register_snippet
from wagtail.snippets.views.snippets import SnippetViewSet

from .models import StudentProfile


class StudentProfileViewSet(SnippetViewSet):
    model = StudentProfile
    icon = "group"
    menu_label = "Étudiants"
    menu_order = 40
    add_to_admin_menu = True
    list_display = [
        "user", "school", "diet", "weekly_budget", "dishes_per_week", "delivery_mode",
        "collection_point", "onboarding_completed", "created_at",
    ]
    list_filter = ["diet", "delivery_mode", "collection_point", "onboarding_completed"]
    search_fields = ["user__email", "user__first_name", "user__last_name", "school"]
    list_export = [
        "user", "school", "diet", "weekly_budget", "dishes_per_week", "delivery_mode",
        "collection_point", "onboarding_completed", "created_at",
    ]
    export_filename = "cabas_etudiants"


register_snippet(StudentProfileViewSet)
