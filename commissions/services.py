"""Domain services for recording issued-policy commissions and payout splits."""

from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction

from .models import Commission, CommissionSplit


@transaction.atomic
def record_policy_commission(policy):
    """Create the brokerage commission and configured partner splits once."""
    commission, created = Commission.objects.get_or_create(
        policy=policy,
        defaults={
            'brokerage': policy.brokerage,
            'base_amount': policy.premium,
            'total_amount': policy.commission_amount,
        },
    )
    if not created:
        return commission

    partners = (
        ('agent', policy.agent, policy.agent.commission_percent if policy.agent_id else None),
        (
            'producer',
            policy.producer,
            policy.producer.commission_percent if policy.producer_id else None,
        ),
    )
    for party_type, partner, percent in partners:
        if partner is None or percent is None or percent == 0:
            continue
        amount = (commission.total_amount * percent / Decimal('100')).quantize(
            Decimal('0.01'), rounding=ROUND_HALF_UP
        )
        values = {
            'brokerage': policy.brokerage,
            'commission': commission,
            'party_type': party_type,
            'percent': percent,
            'amount': amount,
        }
        values['agent' if party_type == 'agent' else 'producer'] = partner
        CommissionSplit.objects.create(**values)
    return commission
