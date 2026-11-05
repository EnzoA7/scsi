"""Django application configuration for insurers and insurance branches."""

from django.apps import AppConfig


class InsurersConfig(AppConfig):
    """Register insurer and branch domain models."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'insurers'
    verbose_name = 'Seguradoras e ramos'
