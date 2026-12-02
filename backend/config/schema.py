"""OpenAPI description of the allauth session token, so that drf-spectacular
documents how the mobile app authenticates (header X-Session-Token)."""
from drf_spectacular.extensions import OpenApiAuthenticationExtension


class XSessionTokenScheme(OpenApiAuthenticationExtension):
    target_class = "allauth.headless.contrib.rest_framework.authentication.XSessionTokenAuthentication"
    name = "sessionToken"

    def get_security_definition(self, auto_schema):
        return {
            "type": "apiKey",
            "in": "header",
            "name": "X-Session-Token",
            "description": "Jeton de session renvoyé par /_allauth/app/v1/auth/login (appli mobile).",
        }
