from unittest import mock

from django.core import mail
from django.test import Client, TestCase
from rest_framework.test import APIClient

from accounts.models import User
from config.testing import make_admin, make_catalogue, make_point

PASSWORD = "un-mot-de-passe-solide-42"


class SignupAndProfileTests(TestCase):
    def setUp(self):
        _, _, self.tags, self.allergens = make_catalogue()
        self.point = make_point()

    def test_web_signup_login_and_onboarding(self):
        client = Client()  # same calls as the React app (session cookie)
        response = client.post(
            "/_allauth/browser/v1/auth/signup",
            {"email": "nouvelle@test.fr", "password": PASSWORD},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        me = client.get("/api/me/").json()
        self.assertEqual((me["role"], me["profile_completed"]), ("student", False))

        response = client.put(
            "/api/me/profile/",
            {
                "first_name": "Nora", "diet": "vegetarian", "allergens": [self.allergens["gluten"].id],
                "liked_tags": [self.tags["riz"].id], "weekly_budget": "40.00", "dishes_per_week": 2,
                "delivery_mode": "pickup", "collection_point": self.point.id,
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["budget_per_meal"], "4.00")  # 40 € / (2 plats x 5)
        me = client.get("/api/me/").json()
        self.assertEqual((me["first_name"], me["profile_completed"]), ("Nora", True))

        client.delete("/_allauth/browser/v1/auth/session")
        self.assertIn(client.get("/api/me/").status_code, (401, 403))
        response = client.post(
            "/_allauth/browser/v1/auth/login",
            {"email": "nouvelle@test.fr", "password": PASSWORD},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)

    def test_profile_validation(self):
        client = Client()
        client.post("/_allauth/browser/v1/auth/signup", {"email": "a@test.fr", "password": PASSWORD},
                    content_type="application/json")
        response = client.put("/api/me/profile/", {"delivery_mode": "pickup"}, content_type="application/json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("collection_point", response.json())
        response = client.put("/api/me/profile/", {"delivery_mode": "home", "city": "Paris"},
                              content_type="application/json")
        self.assertEqual(set(response.json()), {"address_line", "postal_code"})

    def test_mobile_app_uses_a_session_token(self):
        client = APIClient()
        response = client.post("/_allauth/app/v1/auth/signup", {"email": "mobile@test.fr", "password": PASSWORD},
                               format="json")
        self.assertEqual(response.status_code, 200, response.content)
        token = response.json()["meta"]["session_token"]
        response = client.get("/api/me/", HTTP_X_SESSION_TOKEN=token)
        self.assertEqual(response.json()["email"], "mobile@test.fr")

    def test_one_login_opens_the_app_and_the_back_office(self):
        """The administrator logs in once, in the app: the same session opens the back-office.
        (The link given by the API is a path, so that it stays on the address of the app.)"""
        make_admin("equipe@test.fr")
        client = Client()
        self.assertEqual(client.get("/cms/").status_code, 302)  # not connected: sent to the login page
        login_page = client.get("/cms/login/")
        self.assertContains(login_page, "Back-office Cabas")
        self.assertNotContains(login_page, "Password")  # the login page is in French (cms/forms.py)
        response = client.post(
            "/_allauth/browser/v1/auth/login",
            {"email": "equipe@test.fr", "password": PASSWORD},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        me = client.get("/api/me/").json()
        self.assertEqual((me["role"], me["admin_url"]), ("admin", "/cms/"))
        response = client.get(me["admin_url"])
        self.assertEqual(response.status_code, 200)  # no second login
        self.assertContains(response, "Retour au site")
        # The home page shows the figures of Cabas, not the counters and the help of the CMS.
        self.assertContains(response, "cabas-home")
        self.assertNotContains(response, "w-summary")
        self.assertNotContains(response, '"name": "help"')

        # A student who logs in the same way is not let in.
        student = Client()
        student.post("/_allauth/browser/v1/auth/signup", {"email": "curieux@test.fr", "password": PASSWORD},
                     content_type="application/json")
        self.assertIsNone(student.get("/api/me/").json()["admin_url"])
        self.assertNotEqual(student.get("/cms/").status_code, 200)

    def test_options_are_public(self):
        data = APIClient().get("/api/options/").json()
        self.assertEqual(len(data["diets"]), 5)
        self.assertEqual(data["collection_points"][0]["name"], "Point test")
        self.assertEqual(len(data["tags"]), 5)


class WelcomeEmailTests(TestCase):
    def signup(self, email, url="/_allauth/browser/v1/auth/signup"):
        with self.captureOnCommitCallbacks(execute=True):
            return Client().post(url, {"email": email, "password": PASSWORD}, content_type="application/json")

    def test_a_welcome_email_is_sent_at_sign_up(self):
        response = self.signup("nouvelle@test.fr")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, ["nouvelle@test.fr"])
        self.assertEqual(message.subject, "Bienvenue sur Cabas !")
        self.assertIn("http://localhost:5173/bienvenue", message.body)
        html, mimetype = message.alternatives[0]
        self.assertEqual(mimetype, "text/html")
        self.assertIn("Compléter mon profil", html)

    def test_mobile_sign_up_sends_it_too(self):
        self.signup("mobile@test.fr", url="/_allauth/app/v1/auth/signup")
        self.assertEqual([m.to for m in mail.outbox], [["mobile@test.fr"]])

    def test_no_email_for_accounts_created_by_the_team(self):
        make_admin()  # createsuperuser, seed_demo, back-office: not a sign-up
        self.assertEqual(mail.outbox, [])

    def test_a_mail_server_down_does_not_block_the_sign_up(self):
        with mock.patch("django.core.mail.EmailMultiAlternatives.send", side_effect=OSError("SMTP down")), \
                self.assertLogs("accounts.emails", level="ERROR"):
            response = self.signup("malchance@test.fr")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(User.objects.filter(email="malchance@test.fr").exists())
