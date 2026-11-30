"""Django application configuration for tenant-scoped reports."""

from django.apps import AppConfig


class ReportsConfig(AppConfig):
    """Register the reporting application."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'reports'
    verbose_name = 'Relatórios'
