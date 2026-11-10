"""Django application configuration for insurance claims."""

from django.apps import AppConfig


class ClaimsConfig(AppConfig):
    """Register claim models and admin integration."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'claims'
    verbose_name = 'Sinistros'
