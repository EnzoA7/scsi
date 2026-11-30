"""Create a usable default pipeline when a brokerage is onboarded."""

from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from accounts.models import Brokerage

from .models import Deal, DealStageHistory, Pipeline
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


@receiver(pre_save, sender=Deal, dispatch_uid='crm.remember_deal_stage')
def remember_deal_stage(sender, instance, **kwargs):
    """Capture the stored stage so ordinary deal edits can be audited."""
    if not instance.pk:
        instance._previous_stage_id = None
        return
    instance._previous_stage_id = (
        Deal.objects.filter(pk=instance.pk)
        .values_list('stage_id', flat=True)
        .first()
    )


@receiver(post_save, sender=Deal, dispatch_uid='crm.record_deal_stage')
def record_deal_stage(sender, instance, created, **kwargs):
    """Record initial placement and model-based stage changes."""
    previous_stage_id = getattr(instance, '_previous_stage_id', None)
    if created or (
        previous_stage_id is not None
        and previous_stage_id != instance.stage_id
    ):
        DealStageHistory.objects.create(
            brokerage_id=instance.brokerage_id,
            deal=instance,
            from_stage_id=None if created else previous_stage_id,
            to_stage_id=instance.stage_id,
        )
