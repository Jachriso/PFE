"""Forms of the back-office adjusted for Cabas."""
from wagtail.admin.forms.auth import LoginForm


class CabasLoginForm(LoginForm):
    """Login page of the back-office: Wagtail leaves the label of the password in English."""

    def __init__(self, request=None, *args, **kwargs):
        super().__init__(request, *args, **kwargs)
        self.fields["password"].label = "Mot de passe"
