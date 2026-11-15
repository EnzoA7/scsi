"""Application configuration for brokerage commissions and partner splits."""

from django.apps import AppConfig


class CommissionsConfig(AppConfig):
    """Register commission creation hooks for newly issued policies."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'commissions'
    verbose_name = 'Comissões e repasses'

    def ready(self):
        """Connect commission recording to policy creation."""
        from . import signals  # noqa: F401
