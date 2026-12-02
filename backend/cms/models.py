"""Editorial content (À propos, FAQ, mentions légales...), written by non-developers in
Wagtail with drafts, review and history, and read by the React app through /api/pages/."""
from django.db import models
from wagtail.admin.panels import FieldPanel
from wagtail.fields import RichTextField
from wagtail.models import Page


class ContentPage(Page):
    intro = models.TextField("chapeau", blank=True)
    body = RichTextField("contenu", blank=True)
    show_in_footer = models.BooleanField(
        "lien dans le pied de page de l'appli", default=True
    )

    content_panels = Page.content_panels + [FieldPanel("intro"), FieldPanel("body")]
    promote_panels = Page.promote_panels + [FieldPanel("show_in_footer")]

    template = "cms/content_page.html"

    class Meta:
        verbose_name = "page de contenu"
        verbose_name_plural = "pages de contenu"
