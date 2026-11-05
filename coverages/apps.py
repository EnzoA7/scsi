"""Django application configuration for covered items and coverages."""

from django.apps import AppConfig


class CoveragesConfig(AppConfig):
    """Register covered-item and coverage domain models."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'coverages'
    verbose_name = 'Itens cobertos e coberturas'
