from django import template

from cms.wagtail_hooks import site_url

register = template.Library()


@register.simple_tag
def cabas_site_url(path=""):
    """Address of a page of the React app, for the links "Retour au site" of the back-office."""
    return site_url(path)


@register.filter
def euros(value):
    """12.5 → « 12,50 € » (French format)."""
    from ordering.exports import euros as format_euros

    return format_euros(value)
