"""Django application configuration for policy endorsements."""

from django.apps import AppConfig


class EndorsementsConfig(AppConfig):
    """Register endorsement models and admin integration."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'endorsements'
    verbose_name = 'Endossos'
