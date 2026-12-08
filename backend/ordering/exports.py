"""PDF export of the back-office lists (Commandes, Étudiants), next to Wagtail's CSV and Excel.

The lists are the existing snippet lists: PdfExportMixin adds « Télécharger PDF » to their
menu, with the same columns (list_export) and the same filters (e.g. one week) as the other
two formats, and a total line for the amounts.
"""
from __future__ import annotations

import io
from decimal import Decimal
from xml.sax.saxutils import escape

from django.utils.functional import cached_property
from wagtail.admin.widgets.button import Button


def euros(value: Decimal) -> str:
    """12.5 → « 12,50 € » (French format, for the PDF and the lists)."""
    sign = "-" if value < 0 else ""
    return f"{sign}{abs(value):.2f} €".replace(".", ",")


def file_part(text: str) -> str:
    """« Décembre 2026 » → « decembre-2026 »: plain ASCII, safe in a file name on every system."""
    import re
    import unicodedata

    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-")


def export_filename(base: str, *parts: str, period: str = "") -> str:
    """cabas_commandes + « Camille TEST » + period « décembre 2026 » → cabas_commandes_Camille-TEST_decembre-2026.
    Without a period (no week or month chosen), the day of the export is added instead:
    cabas_commandes_Camille-TEST_2026-12-08."""
    from django.utils import timezone

    pieces = [base, *(file_part(p) for p in parts if p), file_part(period) or f"{timezone.localdate():%Y-%m-%d}"]
    return "_".join(p for p in pieces if p)


class PdfExportMixin:
    """For a Wagtail IndexView with list_export: ?export=pdf downloads the filtered list as a PDF."""

    FORMAT_PDF = "pdf"
    FORMATS = ("xlsx", "csv", "pdf")
    pdf_title = ""

    def get_pdf_title(self) -> str:
        return self.pdf_title or str(self.model._meta.verbose_name_plural).capitalize()

    def as_spreadsheet(self, queryset, spreadsheet_format):
        if spreadsheet_format != self.FORMAT_PDF:
            return super().as_spreadsheet(queryset, spreadsheet_format)
        from django.http import HttpResponse

        headers = [self.get_heading(queryset, field) for field in self.list_export]
        rows = [list(self.to_row_dict(item).values()) for item in queryset]
        rows = [[v if isinstance(v, (Decimal, int)) else self.preprocess_field_value("", v, "csv") for v in r]
                for r in rows]
        money = [i for i in range(len(headers)) if any(isinstance(r[i], Decimal) for r in rows)]
        total = ["" for _ in headers]
        total[0] = f"TOTAL ({len(rows)})"
        for i in money:
            total[i] = sum((r[i] for r in rows if isinstance(r[i], Decimal)), Decimal("0"))
        table = {"title": self.get_pdf_title(), "headers": headers, "rows": rows, "total": total, "money": money}
        response = HttpResponse(to_pdf(table), content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{self.get_filename()}.pdf"'
        return response

    @cached_property
    def header_more_buttons(self):
        buttons = super().header_more_buttons.copy()
        if self.show_export_buttons:
            buttons.append(Button("Télécharger PDF", url=self.get_export_url("pdf"), icon_name="download", priority=95))
        return buttons


def to_pdf(table: dict) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    ink, red, light_red, line = (colors.HexColor(c) for c in ("#2A1A1E", "#B23A41", "#FBE9EA", "#EADFD8"))
    styles = getSampleStyleSheet()
    cell = styles["BodyText"].clone("cell", fontSize=8, leading=10, textColor=ink)
    title = styles["Title"].clone("cabas", alignment=0, textColor=red, fontSize=18, spaceAfter=2)
    money = set(table["money"])

    def fmt(i, v):
        if i in money and isinstance(v, Decimal):
            return euros(v)
        return Paragraph(escape(str(v)), cell) if isinstance(v, str) else v

    head = styles["BodyText"].clone("head", fontName="Helvetica-Bold", fontSize=8, leading=10, textColor=ink)
    data = [[Paragraph(escape(str(h)), head) for h in table["headers"]], *[[fmt(i, v) for i, v in enumerate(r)] for r in table["rows"]],
            [fmt(i, v) for i, v in enumerate(table["total"])]]
    # Column widths: each column gets at least its longest word (no word is cut), then the rest of
    # the page is shared in proportion to the longest text of each column.
    def text(v):
        return euros(v) if isinstance(v, Decimal) else str(v)

    columns = list(zip(table["headers"], *table["rows"], table["total"]))
    char, pad = 4.6, 12  # average width of a character in Helvetica 8 pt, cell padding (points)
    least = [max(len(w) for v in col for w in (text(v).split() or [""])) * char + pad for col in columns]
    want = [min(max(len(text(v)) for v in col), 45) * char + pad for col in columns]
    page_width = landscape(A4)[0] - 24 * mm
    extra = max(page_width - sum(least), 0)
    room = [w - m for w, m in zip(want, least)]
    widths = [m + extra * r / (sum(room) or 1) for m, r in zip(least, room)]
    if sum(widths) > page_width:
        widths = [w * page_width / sum(widths) for w in widths]
    grid = Table(data, repeatRows=1, colWidths=widths)
    style = [
        ("FONT", (0, 0), (-1, -1), "Helvetica", 8),
        ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8),
        ("FONT", (0, -1), (-1, -1), "Helvetica-Bold", 8),
        ("TEXTCOLOR", (0, 0), (-1, -1), ink),
        ("BACKGROUND", (0, 0), (-1, 0), light_red),
        ("LINEBELOW", (0, 0), (-1, -1), 0.5, line),
        ("LINEABOVE", (0, -1), (-1, -1), 1, ink),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    for i in money:
        style.append(("ALIGN", (i, 0), (i, -1), "RIGHT"))
    grid.setStyle(TableStyle(style))
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(A4), leftMargin=12 * mm, rightMargin=12 * mm,
                            topMargin=12 * mm, bottomMargin=12 * mm, title=f"Cabas · {table['title']}")
    doc.build([Paragraph(f"Cabas · {table['title']}", title), Spacer(1, 4 * mm), grid])
    return buffer.getvalue()
