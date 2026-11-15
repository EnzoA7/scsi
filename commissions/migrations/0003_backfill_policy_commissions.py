"""Create commission statements for policies issued before this sprint."""

from decimal import Decimal, ROUND_HALF_UP

from django.db import migrations


def create_existing_policy_commissions(apps, schema_editor):
    """Backfill brokerage commissions and any configured partner splits."""
    Policy = apps.get_model('policies', 'Policy')
    Commission = apps.get_model('commissions', 'Commission')
    CommissionSplit = apps.get_model('commissions', 'CommissionSplit')
    database = schema_editor.connection.alias

    policies = Policy.objects.using(database).select_related('agent', 'producer')
    for policy in policies.iterator(chunk_size=500):
        commission, _ = Commission.objects.using(database).get_or_create(
            policy_id=policy.pk,
            defaults={
                'brokerage_id': policy.brokerage_id,
                'base_amount': policy.premium,
                'total_amount': policy.commission_amount,
            },
        )
        for party_type, partner, percent in (
            (
                'agent',
                policy.agent,
                policy.agent.commission_percent if policy.agent_id else None,
            ),
            (
                'producer',
                policy.producer,
                policy.producer.commission_percent if policy.producer_id else None,
            ),
        ):
            if partner is None or percent is None or percent == 0:
                continue
            amount = (
                commission.total_amount * percent / Decimal('100')
            ).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            partner_field = 'agent_id' if party_type == 'agent' else 'producer_id'
            defaults = {
                'brokerage_id': policy.brokerage_id,
                'commission_id': commission.pk,
                'party_type': party_type,
                'percent': percent,
                'amount': amount,
                partner_field: partner.pk,
            }
            CommissionSplit.objects.using(database).get_or_create(
                commission_id=commission.pk,
                party_type=party_type,
                **{partner_field: partner.pk},
                defaults=defaults,
            )


class Migration(migrations.Migration):

    dependencies = [
        ('commissions', '0002_initial'),
        ('policies', '0003_policy_agent_policy_producer'),
    ]

    operations = [
        migrations.RunPython(
            create_existing_policy_commissions,
            migrations.RunPython.noop,
        ),
    ]
