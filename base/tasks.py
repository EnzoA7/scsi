from celery import shared_task


@shared_task(name='base.tasks.sample_task')
def sample_task():
    """Task simples para validar a integração local do Celery."""
    return 'Celery executado com sucesso.'
