"""Signals of the accounts app (connected in AccountsConfig.ready)."""
from allauth.account.signals import user_signed_up
from django.db import transaction
from django.dispatch import receiver

from .emails import send_welcome_email


@receiver(user_signed_up, dispatch_uid="accounts_welcome_email")
def welcome_new_user(request, user, **kwargs):
    # Sent once the account is really saved in the database.
    transaction.on_commit(lambda: send_welcome_email(user))
