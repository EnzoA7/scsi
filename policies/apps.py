"""Django application configuration for insurance policies."""

from django.apps import AppConfig


class PoliciesConfig(AppConfig):
    """Register policy models and admin integration."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'policies'
    verbose_name = 'Apólices'
