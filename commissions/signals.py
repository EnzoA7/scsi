"""Record commission rows when new insurance policies are issued."""

from django.db.models.signals import post_save
from django.dispatch import receiver

from policies.models import Policy

from .services import record_policy_commission


@receiver(post_save, sender=Policy, dispatch_uid='commissions.record_policy_commission')
def create_policy_commission(sender, instance, created, **kwargs):
    """Record the brokerage commission and splits for a newly created policy."""
    if created:
        record_policy_commission(instance)
