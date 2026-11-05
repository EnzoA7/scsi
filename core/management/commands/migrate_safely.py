"""Run Django migrations while holding a PostgreSQL advisory lock."""

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import connection

LOCK_KEY = 74200


class Command(BaseCommand):
    """Apply migrations without allowing concurrent migration runners."""

    help = 'Aplica migrations sob advisory lock do PostgreSQL.'

    def handle(self, *args, **options):
        """Acquire the database lock, migrate, and release it reliably."""
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_advisory_lock(%s)', [LOCK_KEY])
            try:
                # Keep the lock until migrate returns, including on exceptions.
                self.stdout.write('Lock de migrations adquirido.')
                call_command('migrate', interactive=False)
            finally:
                cursor.execute('SELECT pg_advisory_unlock(%s)', [LOCK_KEY])
                self.stdout.write('Lock de migrations liberado.')
