"""Template tags of the package's own templates."""

from django import template

try:
    from django.utils.csp import nonce_attr
except ImportError:  # Django 5.2 has no CSP support
    nonce_attr = None

register = template.Library()


@register.simple_tag(takes_context=True)
def admin_htmx_media(context):
    """The admin's media, printed as ``{% csp_nonce_attr media %}`` prints it: with the CSP nonce when there is one."""
    media = context["admin_htmx_media"]
    return nonce_attr(context, media) if nonce_attr else media
