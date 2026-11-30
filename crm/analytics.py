"""Historical CRM funnel metrics shared by reports and the dashboard."""

from django.db.models import Count

from .models import DealStageHistory


def stage_conversion_rates(user, pipeline, deals, filters):
    """Calculate direct stage-to-stage rates from recorded deal movements.

    Deals created before stage history was introduced still contribute to the
    current-stage counts, but not to historical conversion rates.
    """
    stages = list(pipeline.stages.filter(
        brokerage_id=user.brokerage_id
    ).order_by('order', 'pk'))
    history = DealStageHistory.objects.filter(
        brokerage_id=user.brokerage_id,
        deal__in=deals,
    )
    date_to = filters.get('date_to')
    if date_to:
        history = history.filter(moved_at__date__lte=date_to)

    reached = {
        row['to_stage_id']: row['deals']
        for row in history.order_by().values('to_stage_id').annotate(
            deals=Count('deal_id', distinct=True)
        )
    }
    transitions = {
        (row['from_stage_id'], row['to_stage_id']): row['deals']
        for row in history.order_by().values(
            'from_stage_id', 'to_stage_id'
        ).annotate(deals=Count('deal_id', distinct=True))
    }
    tracked_deals = history.values('deal_id').distinct().count()
    rates = {}
    for index, stage in enumerate(stages):
        if index == 0:
            denominator = tracked_deals
            converted = transitions.get((None, stage.pk), 0)
        else:
            previous_stage = stages[index - 1]
            denominator = reached.get(previous_stage.pk, 0)
            converted = transitions.get((previous_stage.pk, stage.pk), 0)
        rates[stage.pk] = (
            f'{converted * 100 / denominator:.1f}%'
            if denominator
            else '—'
        )
    return rates
