"""Import or update ingredient prices from a CSV file (e.g. the "Ingrédients" tab of the Excel, saved as CSV).

    python manage.py import_ingredients ingredients.csv

Columns (header on the first line, ";" or "," as separator, decimal comma accepted):
    nom ; format ; quantite ; unite ; prix_ht ; tva ; magasin ; date
    Riz basmati ; sac 5 kg ; 5000 ; g ; 9,49 ; 0,055 ; Metro ; 2026-11-20

unite: g, ml, piece or portion. tva, magasin and date may be empty (tva = 5,5 % by default).
An ingredient with the same name and format is updated, otherwise it is created.
The prices of the dishes that use it are computed again.
"""
import csv
from datetime import date
from decimal import Decimal, InvalidOperation

from django.core.management.base import BaseCommand, CommandError

from catalogue.models import Ingredient

COLUMNS = ["nom", "format", "quantite", "unite", "prix_ht", "tva", "magasin", "date"]


def number(text: str, field: str, line: int) -> Decimal:
    try:
        return Decimal(text.strip().replace(" ", "").replace(",", "."))
    except InvalidOperation:
        raise CommandError(f"Ligne {line} : « {text} » n'est pas un nombre ({field}).")


class Command(BaseCommand):
    help = "Importe les prix des ingrédients depuis un fichier CSV."

    def add_arguments(self, parser):
        parser.add_argument("path", help="Fichier CSV (colonnes : " + ", ".join(COLUMNS) + ")")

    def handle(self, path, **options):
        with open(path, encoding="utf-8-sig", newline="") as file:
            sample = file.read(2048)
            file.seek(0)
            delimiter = ";" if sample.count(";") >= sample.count(",") else ","
            reader = csv.DictReader(file, delimiter=delimiter)
            reader.fieldnames = [name.strip().lower() for name in reader.fieldnames or []]
            missing = {"nom", "quantite", "unite", "prix_ht"} - set(reader.fieldnames)
            if missing:
                raise CommandError("Colonnes manquantes : " + ", ".join(sorted(missing)))
            units = {choice.value for choice in Ingredient.Unit}
            created = updated = 0
            for line, row in enumerate(reader, start=2):
                row = {key: (value or "").strip() for key, value in row.items() if key}
                if not row.get("nom"):
                    continue
                unit = row["unite"].lower()
                if unit not in units:
                    raise CommandError(f"Ligne {line} : unité « {unit} » inconnue (g, ml, piece ou portion).")
                values = {
                    "pack_quantity": number(row["quantite"], "quantite", line),
                    "unit": unit,
                    "pack_price_ht": number(row["prix_ht"], "prix_ht", line),
                    "price_source": row.get("magasin", ""),
                }
                if row.get("tva"):
                    values["vat_rate"] = number(row["tva"], "tva", line)
                if row.get("date"):
                    try:
                        values["price_checked_on"] = date.fromisoformat(row["date"])
                    except ValueError:
                        raise CommandError(f"Ligne {line} : date « {row['date']} » à écrire AAAA-MM-JJ.")
                ingredient = Ingredient.objects.filter(name=row["nom"], pack_label=row.get("format", "")).first()
                if ingredient is None:
                    ingredient = Ingredient(name=row["nom"], pack_label=row.get("format", ""))
                    created += 1
                else:
                    updated += 1
                for key, value in values.items():
                    setattr(ingredient, key, value)
                ingredient.save()  # also recomputes the dishes that use it
        self.stdout.write(self.style.SUCCESS(f"{created} ingrédient(s) créé(s), {updated} mis à jour."))
