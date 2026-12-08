"""E-mails sent to the users of Cabas.

For now only one: the welcome e-mail, sent when someone creates an account
(web app or mobile app). In development the e-mails are printed in the terminal
of `python manage.py runserver` (console backend, see .env.example).
"""
import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string

logger = logging.getLogger(__name__)


def send_welcome_email(user) -> bool:
    """Sends the welcome e-mail. Never raises: a mail server that is down must
    not prevent the sign-up. Returns True if the e-mail was handed to the server."""
    context = {
        "user": user,
        "first_name": user.first_name,
        "frontend_url": settings.FRONTEND_URL,
        "onboarding_url": f"{settings.FRONTEND_URL}/bienvenue",
    }
    subject = render_to_string("accounts/email/bienvenue_subject.txt", context).strip()
    text = render_to_string("accounts/email/bienvenue.txt", context)
    html = render_to_string("accounts/email/bienvenue.html", context)
    message = EmailMultiAlternatives(subject, text, settings.DEFAULT_FROM_EMAIL, [user.email])
    message.attach_alternative(html, "text/html")
    try:
        message.send()
    except Exception:  # SMTP down, wrong password in .env...
        logger.exception("E-mail de bienvenue non envoyé à %s", user.email)
        return False
    return True
