"""Django application configuration for tenant-scoped CRM records."""

from django.apps import AppConfig


class CrmConfig(AppConfig):
    """Configure the CRM app and register brokerage onboarding hooks."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'crm'
    verbose_name = 'CRM'

    def ready(self):
        """Load CRM signal handlers after models are ready."""
        from . import signals  # noqa: F401
