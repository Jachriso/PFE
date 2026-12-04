"""Look and navigation of the back-office (Wagtail): Cabas colours and a link back to the app.

The logo, the favicon and the titles are in cms/templates/wagtailadmin/ (templates of Wagtail
extended by name), the colours in cms/static/cms/admin.css.
"""
from django.conf import settings
from django.templatetags.static import static
from django.utils.html import format_html
from wagtail import hooks
from wagtail.admin.menu import MenuItem


def site_url(path: str = "") -> str:
    """Address of a page of the React app (settings.FRONTEND_URL)."""
    return f"{settings.FRONTEND_URL}{path}"


@hooks.register("insert_global_admin_css")
def cabas_admin_css():
    return format_html('<link rel="stylesheet" href="{}">', static("cms/admin.css"))


@hooks.register("register_admin_menu_item")
def register_back_to_site_menu_item():
    # First entry of the menu: the administrator comes from the app (profile page) and goes back to it.
    return MenuItem("Retour au site", site_url("/profil"), icon_name="arrow-left", order=1)


@hooks.register("construct_homepage_summary_items", order=1000)
def hide_cms_counters(request, summary_items):
    # The home page shows the figures of the week (ordering.wagtail_hooks.WeekSummaryPanel),
    # not the number of pages, images and documents of the CMS. Runs last (order=1000):
    # Wagtail adds these counters with the same hook.
    summary_items.clear()


@hooks.register("construct_main_menu")
def hide_wagtail_help(request, menu_items):
    # "Aide" lists the novelties of Wagtail and its editor guide (in English): noise for the team.
    menu_items[:] = [item for item in menu_items if item.name != "help"]
