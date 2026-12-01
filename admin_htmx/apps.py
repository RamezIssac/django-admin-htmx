from django.apps import AppConfig


class AdminHtmxConfig(AppConfig):
    """The admin_htmx app: its static files and system checks."""

    name = "admin_htmx"
    verbose_name = "Admin htmx"

    def ready(self):
        """Register the system checks."""
        from . import checks  # noqa: F401
