"""Tenant- and role-scoped KPI, chart, and insight aggregation."""

from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, Sum
from django.db.models.functions import TruncMonth
from django.utils import timezone

from claims.models import Claim
from clients.models import Client
from commissions.models import Commission, CommissionSplit
from crm.analytics import stage_conversion_rates
from crm.models import Deal, Pipeline
from insurers.models import InsuranceCompany
from policies.models import Policy
from reports.selectors import (
    apply_dimensions,
    apply_period,
    visible_queryset,
)


def _filtered(model, user, filters, *, prefix='', date_field=None):
    """Return a role-scoped queryset with shared dimensions and dates applied."""
    queryset = apply_dimensions(
        visible_queryset(model, user), filters, prefix=prefix
    )
    if date_field:
        queryset = apply_period(queryset, filters, date_field)
    return queryset


def _chart(labels, values, colors=None):
    """Build a JSON-safe chart series for ApexCharts and HTML fallbacks."""
    return {
        'labels': labels,
        'values': [float(value or 0) for value in values],
        'colors': colors or [],
    }


def _monthly_series(queryset, group_field, value_field):
    """Aggregate a monetary series by month in the database."""
    rows = queryset.order_by().annotate(
        month=TruncMonth(group_field)
    ).values('month').annotate(
        amount=Sum(value_field)
    ).order_by('month')
    return {
        row['month'].strftime('%m/%Y'): row['amount'] or Decimal('0.00')
        for row in rows
    }


def _commission_querysets(user, filters):
    """Return an owner commission series or only the user's payout series."""
    if user.is_superuser or user.role == 'owner':
        commissions = _filtered(
            Commission,
            user,
            filters,
            prefix='policy__',
            date_field='policy__start_date',
        )
        return commissions, None
    splits = _filtered(
        CommissionSplit,
        user,
        filters,
        prefix='commission__policy__',
        date_field='commission__policy__start_date',
    )
    return None, splits


def build_dashboard(user, filters):
    """Aggregate the brokerage dashboard without crossing role or tenant scope."""
    today = timezone.localdate()
    active_policies = _filtered(
        Policy, user, filters, date_field='start_date'
    ).filter(
        status=Policy.Status.ACTIVE,
        start_date__lte=today,
        end_date__gte=today,
    )
    visible_policies = _filtered(
        Policy, user, filters, date_field='start_date'
    )

    clients = apply_period(
        visible_queryset(Client, user), filters, 'created_at__date'
    )
    if any(filters.get(key) for key in ('insurer', 'branch', 'agent', 'producer')):
        clients = clients.filter(
            pk__in=visible_policies.values('client_id')
        )

    claims = _filtered(
        Claim,
        user,
        filters,
        prefix='policy__',
        date_field='occurrence_date',
    )
    open_claims = claims.filter(
        status__in=(Claim.Status.OPEN, Claim.Status.IN_ANALYSIS)
    )
    deals = _filtered(Deal, user, filters, date_field='created_at__date')
    open_deals = deals.filter(
        stage__is_won=False,
        stage__is_lost=False,
    )

    commission_queryset, split_queryset = _commission_querysets(user, filters)
    if commission_queryset is not None:
        received = commission_queryset.filter(
            status=Commission.Status.PAID
        ).aggregate(total=Sum('total_amount'))['total'] or Decimal('0.00')
        pending = commission_queryset.filter(
            status=Commission.Status.PENDING
        ).aggregate(total=Sum('total_amount'))['total'] or Decimal('0.00')
    else:
        received = split_queryset.filter(
            status=CommissionSplit.Status.PAID
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
        pending = split_queryset.filter(
            status=CommissionSplit.Status.PENDING
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

    monthly_premiums = _monthly_series(
        visible_policies, 'start_date', 'premium'
    )
    if commission_queryset is not None:
        monthly_commissions = _monthly_series(
            commission_queryset, 'policy__start_date', 'total_amount'
        )
    else:
        monthly_commissions = _monthly_series(
            split_queryset, 'commission__policy__start_date', 'amount'
        )
    months = sorted(set(monthly_premiums) | set(monthly_commissions))

    by_branch = active_policies.order_by().values(
        'branch__name'
    ).annotate(count=Count('pk')).order_by('-count', 'branch__name')
    by_claim_status = claims.order_by().values(
        'status'
    ).annotate(count=Count('pk')).order_by('-count', 'status')
    claim_labels = dict(Claim.Status.choices)
    by_insurer = active_policies.order_by().values(
        'insurance_company__name'
    ).annotate(
        count=Count('pk'),
        premium=Sum('premium'),
    ).order_by('-premium', 'insurance_company__name')[:5]

    productivity = []
    for record in active_policies.order_by().values(
        'agent__name'
    ).annotate(count=Count('pk'), premium=Sum('premium')).order_by('-count')[:5]:
        if record['agent__name']:
            productivity.append((
                f"Agente · {record['agent__name']}",
                record['count'],
            ))
    for record in active_policies.order_by().values(
        'producer__name'
    ).annotate(count=Count('pk'), premium=Sum('premium')).order_by('-count')[:5]:
        if record['producer__name']:
            productivity.append((
                f"Produtor · {record['producer__name']}",
                record['count'],
            ))
    productivity.sort(key=lambda item: (-item[1], item[0]))
    productivity = productivity[:8]

    pipeline = Pipeline.objects.filter(
        brokerage_id=user.brokerage_id
    ).order_by('-is_default', 'name', 'pk').first()
    funnel = []
    if pipeline:
        funnel_deals = deals.filter(stage__pipeline=pipeline)
        grouped_stages = {
            row['stage_id']: row['count']
            for row in funnel_deals.order_by().values('stage_id').annotate(
                count=Count('pk')
            )
        }
        total_deals = funnel_deals.count()
        conversion_rates = stage_conversion_rates(
            user, pipeline, funnel_deals, filters
        )
        largest_stage_count = max(grouped_stages.values(), default=0)
        for stage in pipeline.stages.filter(
            brokerage_id=user.brokerage_id
        ).order_by('order', 'pk'):
            count = grouped_stages.get(stage.pk, 0)
            funnel.append({
                'name': stage.name,
                'count': count,
                'rate': conversion_rates.get(stage.pk, '—'),
                'width': (
                    round(count * 100 / largest_stage_count, 1)
                    if largest_stage_count
                    else 0
                ),
                'color': stage.color,
            })

    insights = []
    due_policies = _filtered(
        Policy, user, filters, date_field='start_date'
    ).filter(
        status=Policy.Status.ACTIVE,
        end_date__gte=today,
        end_date__lte=today + timedelta(days=30),
    )
    due_count = due_policies.count()
    if due_count:
        insights.append({
            'icon': 'feather-calendar',
            'variant': 'warning',
            'title': 'Apólices a vencer',
            'message': f'{due_count} apólice(s) vencem nos próximos 30 dias.',
            'url': '/renewals/policies-due/',
        })

    stalled_claims = claims.filter(
        status=Claim.Status.IN_ANALYSIS,
        updated_at__lte=timezone.now() - timedelta(days=15),
    ).count()
    if stalled_claims:
        insights.append({
            'icon': 'feather-alert-circle',
            'variant': 'danger',
            'title': 'Sinistros parados em análise',
            'message': f'{stalled_claims} sinistro(s) estão sem atualização há mais de 15 dias.',
            'url': '/claims/',
        })

    stalled_deals = open_deals.filter(
        updated_at__lte=timezone.now() - timedelta(days=14)
    ).count()
    if stalled_deals:
        insights.append({
            'icon': 'feather-clock',
            'variant': 'warning',
            'title': 'Negociações sem movimentação',
            'message': f'{stalled_deals} negociação(ões) não são atualizadas há mais de 14 dias.',
            'url': '/crm/',
        })

    current_portfolio = active_policies.filter(end_date__gte=today)
    total_premium = current_portfolio.aggregate(
        total=Sum('premium')
    )['total'] or Decimal('0.00')
    insurer_exposure = current_portfolio.order_by().values(
        'insurance_company__name'
    ).annotate(total=Sum('premium')).order_by('-total')[:3]
    concentrated_insurers = list(insurer_exposure)
    insurer_total = sum(
        (row['total'] or Decimal('0.00') for row in concentrated_insurers),
        Decimal('0.00'),
    )
    if total_premium and insurer_total / total_premium >= Decimal('0.70'):
        names = ', '.join(row['insurance_company__name'] for row in concentrated_insurers)
        insights.append({
            'icon': 'feather-pie-chart',
            'variant': 'info',
            'title': 'Concentração por seguradora',
            'message': f'As três maiores seguradoras concentram {(insurer_total / total_premium * 100):.0f}% do prêmio vigente ({names}).',
            'url': '/reports/?report=premiums',
        })

    client_exposure = current_portfolio.order_by().values(
        'client__name'
    ).annotate(total=Sum('premium')).order_by('-total')[:3]
    concentrated_clients = list(client_exposure)
    client_total = sum(
        (row['total'] or Decimal('0.00') for row in concentrated_clients),
        Decimal('0.00'),
    )
    if total_premium and client_total / total_premium >= Decimal('0.70'):
        insights.append({
            'icon': 'feather-users',
            'variant': 'info',
            'title': 'Concentração por cliente',
            'message': f'Os três maiores clientes concentram {(client_total / total_premium * 100):.0f}% do prêmio vigente.',
            'url': '/reports/?report=clients',
        })

    insurer_options = InsuranceCompany.objects.for_user(user)
    if filters.get('insurer'):
        insurer_options = insurer_options.filter(pk=filters['insurer'].pk)

    return {
        'kpis': [
            {'label': 'Clientes na carteira', 'value': clients.distinct().count(), 'icon': 'feather-users', 'color': 'primary'},
            {'label': 'Apólices ativas', 'value': active_policies.count(), 'icon': 'feather-shield', 'color': 'success'},
            {'label': 'Prêmio ativo (R$)', 'value': total_premium, 'icon': 'feather-dollar-sign', 'color': 'info'},
            {'label': 'Comissões recebidas (R$)', 'value': received, 'icon': 'feather-trending-up', 'color': 'success'},
            {'label': 'Comissões pendentes (R$)', 'value': pending, 'icon': 'feather-clock', 'color': 'warning'},
            {'label': 'Sinistros abertos', 'value': open_claims.count(), 'icon': 'feather-alert-circle', 'color': 'danger'},
            {'label': 'Negociações em aberto', 'value': open_deals.count(), 'icon': 'feather-target', 'color': 'primary'},
            {'label': 'Seguradoras no recorte', 'value': insurer_options.count(), 'icon': 'feather-briefcase', 'color': 'info'},
        ],
        'charts': {
            'monthly': {
                'labels': months,
                'premiums': [
                    float(monthly_premiums.get(month, Decimal('0.00')))
                    for month in months
                ],
                'commissions': [
                    float(monthly_commissions.get(month, Decimal('0.00')))
                    for month in months
                ],
            },
            'branches': _chart(
                [row['branch__name'] for row in by_branch],
                [row['count'] for row in by_branch],
            ),
            'claims': _chart(
                [claim_labels.get(row['status'], row['status']) for row in by_claim_status],
                [row['count'] for row in by_claim_status],
            ),
            'insurers': _chart(
                [row['insurance_company__name'] for row in by_insurer],
                [row['premium'] for row in by_insurer],
            ),
            'productivity': _chart(
                [item[0] for item in productivity],
                [item[1] for item in productivity],
            ),
        },
        'funnel': funnel,
        'funnel_note': (
            'A conversão considera movimentações distintas desde a etapa anterior. '
            'Negociações antigas sem histórico aparecem na contagem, mas sem taxa.'
        ),
        'insights': insights,
    }
