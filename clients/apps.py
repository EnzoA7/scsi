"""Django application configuration for client records."""

from django.apps import AppConfig


class ClientsConfig(AppConfig):
    """Register the client-domain models and admin defaults."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'clients'
    verbose_name = 'Clientes'
