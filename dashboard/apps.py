"""Django application configuration for brokerage dashboards."""

from django.apps import AppConfig


class DashboardConfig(AppConfig):
    """Register the management dashboard application."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'dashboard'
    verbose_name = 'Painel'
