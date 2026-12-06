"""Django application configuration for AI-assisted workflows."""

from django.apps import AppConfig


class AiConfig(AppConfig):
    """Register persisted chat sessions and asynchronous AI workflows."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'ai'
    verbose_name = 'Inteligência artificial'
