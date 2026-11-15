"""Application configuration for brokerage agents and producers."""

from django.apps import AppConfig


class PartnersConfig(AppConfig):
    """Register the partner directory application."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'partners'
    verbose_name = 'Parceiros'
