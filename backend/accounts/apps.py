from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "accounts"
    verbose_name = "Comptes"

    def ready(self):
        # Documents the X-Session-Token of the mobile app in the OpenAPI schema.
        import config.schema  # noqa: F401
