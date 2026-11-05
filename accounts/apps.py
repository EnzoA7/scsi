"""Django application configuration for accounts and brokerages."""

from django.apps import AppConfig


class AccountsConfig(AppConfig):
    """Configure account models and register their lifecycle signals."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'accounts'
    verbose_name = 'Contas e corretoras'

    def ready(self):
        """Load account signal handlers after the app registry is ready."""
        from . import signals  # noqa: F401
