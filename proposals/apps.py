"""Django application configuration for insurance proposals."""

from django.apps import AppConfig


class ProposalsConfig(AppConfig):
    """Register proposal models and admin integration."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'proposals'
    verbose_name = 'Propostas'
