from django.test import TestCase
from rest_framework.test import APIClient
from wagtail.models import Page

from .models import ContentPage


class PagesApiTests(TestCase):
    def setUp(self):
        root = Page.objects.get(depth=1)
        self.faq = ContentPage(title="FAQ", slug="faq", intro="Questions", body="<p>Réponses</p>")
        root.add_child(instance=self.faq)
        self.faq.save_revision().publish()
        draft = ContentPage(title="Brouillon", slug="brouillon", live=False)
        root.add_child(instance=draft)

    def test_only_live_pages_are_listed(self):
        slugs = [p["slug"] for p in APIClient().get("/api/pages/").json()]
        self.assertIn("faq", slugs)
        self.assertNotIn("brouillon", slugs)

    def test_page_detail(self):
        data = APIClient().get("/api/pages/faq/").json()
        self.assertEqual(data["title"], "FAQ")
        self.assertIn("Réponses", data["body_html"])
        self.assertEqual(APIClient().get("/api/pages/brouillon/").status_code, 404)
