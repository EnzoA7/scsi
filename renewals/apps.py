"""Django application configuration for policy renewals."""

from django.apps import AppConfig


class RenewalsConfig(AppConfig):
    """Register renewal models and admin integration."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'renewals'
    verbose_name = 'Renovações'
