"""Background tasks shared by the SCSI application."""

from celery import shared_task


@shared_task(name='base.tasks.sample_task')
def sample_task():
    """Verify the local Celery integration with a simple task."""
    return 'Celery executado com sucesso.'
