"""API permissions of the three profiles of Cabas (see accounts.models.User.role).

- student: the only profile that orders (menu of the week, orders, ratings, student profile);
- provider (caterer): only sees the orders received by their own menus;
- admin: manages accounts, menus, caterers, points relais and reports, never orders.

Use them after IsAuthenticated, so that a visitor without account gets the usual
"not authenticated" answer:  permission_classes = [IsAuthenticated, IsStudent]
"""
from rest_framework.permissions import BasePermission


def role_of(request) -> str | None:
    """Role of the connected user, None for a visitor. Computed once per request."""
    user = getattr(request, "user", None)
    if not (user and user.is_authenticated):
        return None
    if not hasattr(request, "_cabas_role"):
        request._cabas_role = user.role
    return request._cabas_role


class IsStudent(BasePermission):
    message = "Réservé aux étudiants : seul un compte étudiant peut commander."

    def has_permission(self, request, view):
        return role_of(request) == "student"


class IsProvider(BasePermission):
    message = "Réservé aux traiteurs."

    def has_permission(self, request, view):
        return role_of(request) == "provider"


class IsCabasAdmin(BasePermission):
    message = "Réservé à l'équipe Cabas."

    def has_permission(self, request, view):
        return role_of(request) == "admin"


class IsProviderOrAdmin(BasePermission):
    message = "Réservé aux prestataires et à l'équipe Cabas."

    def has_permission(self, request, view):
        return role_of(request) in ("provider", "admin")
