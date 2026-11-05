"""Django application configuration for project-level integrations."""

from django.apps import AppConfig


class CoreConfig(AppConfig):
    """Register shared project integrations, including Celery tasks."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'core'

    def ready(self):
        """Discover Celery tasks once the Django app registry is ready."""
        from .celery import app

        app.autodiscover_tasks(force=True)
