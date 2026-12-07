"""Close the menus whose order deadline has passed: threshold reached -> sent to the caterer,
else cancelled with its orders (paid orders are marked refunded).

The app does the same by itself when a page is read (services.close_due_menus). This command
is for a scheduled task (cron / Windows task scheduler), once the deadline has passed:

    python manage.py close_menus
"""
from django.core.management.base import BaseCommand
from django.utils import timezone

from ordering.models import WeeklyMenu
from ordering.services import close_menu


class Command(BaseCommand):
    help = "Ferme les menus dont la date limite est passée (seuil atteint : envoyé, sinon annulé)."

    def handle(self, *args, **options):
        menus = WeeklyMenu.objects.filter(status=WeeklyMenu.Status.PUBLISHED, order_deadline__lte=timezone.now())
        if not menus:
            self.stdout.write("Aucun menu à fermer.")
        for menu in menus:
            dishes = menu.dishes_ordered()
            status = close_menu(menu)
            if status == WeeklyMenu.Status.SENT:
                self.stdout.write(self.style.SUCCESS(
                    f"{menu} : {dishes} plats commandés (seuil {menu.min_dishes}), envoyé au traiteur."
                ))
            else:
                self.stdout.write(self.style.WARNING(
                    f"{menu} : {dishes} plats commandés, seuil de {menu.min_dishes} non atteint : "
                    "menu et commandes annulés, paiements remboursés."
                ))
