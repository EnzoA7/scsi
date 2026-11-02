from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import connection

LOCK_KEY = 74200


class Command(BaseCommand):
    help = 'Aplica migrations sob advisory lock do PostgreSQL.'

    def handle(self, *args, **options):
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_advisory_lock(%s)', [LOCK_KEY])
            try:
                self.stdout.write('Lock de migrations adquirido.')
                call_command('migrate', interactive=False)
            finally:
                cursor.execute('SELECT pg_advisory_unlock(%s)', [LOCK_KEY])
                self.stdout.write('Lock de migrations liberado.')
