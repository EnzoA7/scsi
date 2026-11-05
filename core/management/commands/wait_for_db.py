"""Wait for the configured database to accept connections."""

import time

from django.core.management.base import BaseCommand, CommandError
from django.db import connections
from django.db.utils import InterfaceError, OperationalError


class Command(BaseCommand):
    """Retry database connections until success or the timeout expires."""

    help = 'Aguarda o PostgreSQL ficar disponível até atingir o prazo limite.'

    def add_arguments(self, parser):
        """Define the maximum wait and delay between connection attempts."""
        parser.add_argument(
            '--timeout',
            type=float,
            default=60,
            help='Prazo máximo em segundos (padrão: 60).',
        )
        parser.add_argument(
            '--interval',
            type=float,
            default=1,
            help='Intervalo entre tentativas em segundos (padrão: 1).',
        )

    def handle(self, *args, **options):
        """Wait for PostgreSQL or report an error when the timeout expires."""
        timeout = options['timeout']
        interval = options['interval']
        if timeout < 0:
            raise CommandError('--timeout não pode ser negativo.')
        if interval <= 0:
            raise CommandError('--interval deve ser maior que zero.')

        connection = connections['default']
        deadline = time.monotonic() + timeout
        last_error = None

        while True:
            # A monotonic deadline is unaffected by wall-clock adjustments.
            try:
                connection.ensure_connection()
            except (InterfaceError, OperationalError) as exc:
                last_error = exc
                connection.close()
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise CommandError(
                        f'PostgreSQL indisponível após {timeout:g}s. '
                        f'Último erro: {last_error}'
                    ) from last_error
                self.stdout.write(
                    f'PostgreSQL indisponível; tentando novamente em '
                    f'{min(interval, remaining):.1f}s.'
                )
                time.sleep(min(interval, remaining))
            else:
                self.stdout.write(self.style.SUCCESS('PostgreSQL disponível.'))
                connection.close()
                return
