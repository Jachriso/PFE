from django import template

from cms.wagtail_hooks import site_url

register = template.Library()


@register.simple_tag
def cabas_site_url(path=""):
    """Address of a page of the React app, for the links "Retour au site" of the back-office."""
    return site_url(path)
