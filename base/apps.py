"""Django application configuration for shared platform features."""

from django.apps import AppConfig


class BaseConfig(AppConfig):
    """Register reusable base models, views, and middleware."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'base'
    verbose_name = 'Recursos compartilhados'
