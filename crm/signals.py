"""Create a usable default pipeline when a brokerage is onboarded."""

from django.db.models.signals import post_save
from django.dispatch import receiver

from accounts.models import Brokerage

from .models import Pipeline
from .services import create_default_stages


@receiver(
    post_save,
    sender=Brokerage,
    dispatch_uid='crm.create_default_pipeline_for_brokerage',
)
def create_default_pipeline(sender, instance, created, **kwargs):
    """Create the default pipeline and stages in the signup transaction."""
    if not created:
        return

    pipeline = Pipeline.objects.create(
        brokerage=instance,
        name='Pipeline de vendas',
        is_default=True,
    )
    create_default_stages(pipeline)
