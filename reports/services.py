"""Role-aware, tenant-scoped data builders for the management reports."""

from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncMonth
from django.utils import timezone

from claims.models import Claim
from clients.models import Client
from commissions.models import Commission, CommissionSplit
from crm.analytics import stage_conversion_rates
from crm.models import Deal, Pipeline
from policies.models import Policy
from proposals.models import Proposal
from renewals.models import Renewal

from .selectors import (
    apply_dimensions,
    apply_period,
    apply_status,
    visible_queryset,
)

REPORTS = {
    'clients': 'Carteira de clientes',
    'production': 'Produção: propostas e apólices',
    'premiums': 'Prêmios por seguradora e ramo',
    'commissions': 'Comissões e repasses',
    'claims': 'Sinistros',
    'renewals': 'Renovações e vencimentos',
    'funnel': 'Funil de negociações',
}


def _base_queryset(model, user, filters, *, prefix='', date_field=None):
    """Apply role-aware visibility and the applicable common filters."""
    queryset = apply_dimensions(
        visible_queryset(model, user), filters, prefix=prefix
    )
    if date_field:
        queryset = apply_period(queryset, filters, date_field)
    return queryset


def _money(value):
    """Format a decimal amount consistently in report exports and tables."""
    return f'{(value or Decimal("0.00")):.2f}'


def _date(value):
    """Format optional dates for Brazilian report output."""
    return value.strftime('%d/%m/%Y') if value else '—'


def _status(queryset, filters, model, field='status'):
    """Filter by a submitted state using the selected model's valid values."""
    return apply_status(queryset, filters, model.Status.choices, field=field)


def _client_report(user, filters):
    """Build a client portfolio with active policies and responsible partners."""
    clients = apply_period(
        visible_queryset(Client, user), filters, 'created_at__date'
    ).select_related('created_by')
    policies = _base_queryset(
        Policy,
        user,
        filters,
        date_field='start_date',
    ).select_related('branch', 'producer')
    if filters.get('status'):
        if filters['status'] != 'active':
            policies = policies.none()
        else:
            today = timezone.localdate()
            policies = policies.filter(
                status=Policy.Status.ACTIVE,
                start_date__lte=today,
                end_date__gte=today,
            )
            clients = clients.filter(pk__in=policies.values('client_id'))

    dimension_selected = any(
        filters.get(key) for key in ('insurer', 'branch', 'agent', 'producer')
    )
    if dimension_selected:
        clients = clients.filter(pk__in=policies.values('client_id'))

    related = defaultdict(list)
    active_policy_counts = defaultdict(int)
    today = timezone.localdate()
    for record in policies.values(
        'client_id', 'branch__name', 'producer__name', 'status',
        'start_date', 'end_date',
    ):
        related[record['client_id']].append(record)
        if (
            record['status'] == Policy.Status.ACTIVE
            and record['start_date'] <= today <= record['end_date']
        ):
            active_policy_counts[record['client_id']] += 1

    rows = []
    for client in clients.order_by('name', 'pk'):
        linked = related[client.pk]
        branches = sorted({
            item['branch__name'] for item in linked if item['branch__name']
        })
        producers = sorted({
            item['producer__name'] for item in linked if item['producer__name']
        })
        rows.append([
            client.name,
            _date(client.created_at.date()),
            str(active_policy_counts[client.pk]),
            ', '.join(branches) or '—',
            ', '.join(producers) or '—',
        ])

    active_clients = sum(1 for count in active_policy_counts.values() if count)
    return {
        'title': REPORTS['clients'],
        'columns': ['Cliente', 'Cadastro', 'Apólices ativas', 'Ramos', 'Produtores'],
        'rows': rows,
        'summary': [
            ('Clientes no recorte', str(len(rows))),
            ('Clientes com apólice ativa', str(active_clients)),
            ('Novos no período', str(len(rows))),
        ],
        'note': (
            'A carteira é limitada aos clientes que o seu papel permite consultar. '
            'Um cliente é considerado ativo quando possui ao menos uma apólice ativa.'
        ),
    }


def _production_report(user, filters):
    """Aggregate monthly proposal and policy volumes, premiums, and conversion."""
    proposals = _base_queryset(
        Proposal, user, filters, date_field='created_at__date'
    )
    proposals = _status(proposals, filters, Proposal)
    policies = _base_queryset(
        Policy, user, filters, date_field='created_at__date'
    )
    policies = _status(policies, filters, Policy)

    proposal_months = {
        row['month']: row
        for row in proposals.order_by().annotate(
            month=TruncMonth('created_at')
        ).values('month').annotate(
            proposals=Count('pk'),
            converted=Count('pk', filter=Q(status=Proposal.Status.CONVERTED)),
            proposal_premium=Sum('base_premium'),
        )
    }
    policy_months = {
        row['month']: row
        for row in policies.order_by().annotate(
            month=TruncMonth('created_at')
        ).values('month').annotate(
            policies=Count('pk'),
            policy_premium=Sum('premium'),
        )
    }

    months = sorted(set(proposal_months) | set(policy_months))
    rows = []
    for month in months:
        proposal_data = proposal_months.get(month, {})
        policy_data = policy_months.get(month, {})
        proposal_count = proposal_data.get('proposals', 0)
        converted_count = proposal_data.get('converted', 0)
        rate = (
            f'{converted_count * 100 / proposal_count:.1f}%'
            if proposal_count
            else '—'
        )
        rows.append([
            month.strftime('%m/%Y'),
            str(proposal_count),
            str(policy_data.get('policies', 0)),
            str(converted_count),
            rate,
            _money(proposal_data.get('proposal_premium')),
            _money(policy_data.get('policy_premium')),
        ])
    return {
        'title': REPORTS['production'],
        'columns': [
            'Mês', 'Propostas', 'Apólices', 'Propostas convertidas',
            'Conversão', 'Prêmio cotado (R$)', 'Prêmio emitido (R$)',
        ],
        'rows': rows,
        'summary': [
            ('Propostas', str(sum(item.get('proposals', 0) for item in proposal_months.values()))),
            ('Apólices', str(sum(item.get('policies', 0) for item in policy_months.values()))),
            (
                'Conversão geral',
                (
                    f'{sum(item.get("converted", 0) for item in proposal_months.values()) * 100 / sum(item.get("proposals", 0) for item in proposal_months.values()):.1f}%'
                    if sum(item.get('proposals', 0) for item in proposal_months.values())
                    else '—'
                ),
            ),
        ],
        'note': (
            'A conversão compara propostas marcadas como convertidas com as propostas '
            'criadas no mesmo mês; apólices são agrupadas pela data de criação.'
        ),
    }


def _premium_report(user, filters):
    """Summarize issued premium by insurer and insurance branch."""
    policies = _base_queryset(
        Policy, user, filters, date_field='start_date'
    )
    policies = _status(policies, filters, Policy)
    grouped = policies.order_by().values(
        'insurance_company__name', 'branch__name'
    ).annotate(
        policies=Count('pk'),
        premium=Sum('premium'),
    ).order_by('-premium', 'insurance_company__name', 'branch__name')
    rows = [
        [
            row['insurance_company__name'],
            row['branch__name'],
            str(row['policies']),
            _money(row['premium']),
        ]
        for row in grouped
    ]
    return {
        'title': REPORTS['premiums'],
        'columns': ['Seguradora', 'Ramo', 'Apólices', 'Prêmio (R$)'],
        'rows': rows,
        'summary': [
            ('Apólices', str(sum(row['policies'] for row in grouped))),
            ('Prêmios no recorte (R$)', _money(sum(
                (row['premium'] or Decimal('0.00') for row in grouped),
                Decimal('0.00'),
            ))),
        ],
        'note': 'A distribuição considera os prêmios das apólices visíveis no período.',
    }


def _commission_report(user, filters):
    """Show brokerage commissions only to owners and visible payouts to partners."""
    owner = user.is_superuser or user.role == 'owner'
    rows = []
    if owner:
        commissions = _base_queryset(
            Commission,
            user,
            filters,
            prefix='policy__',
            date_field='created_at__date',
        ).select_related(
            'policy__client', 'policy__insurance_company'
        ).prefetch_related('splits__agent', 'splits__producer')
        commissions = _status(commissions, filters, Commission)
        totals = Decimal('0.00')
        for commission in commissions:
            totals += commission.total_amount
            rows.append([
                'Corretora',
                user.brokerage.trade_name or user.brokerage.name,
                commission.policy.number,
                _money(commission.total_amount),
                commission.get_status_display(),
                _date(commission.paid_at.date() if commission.paid_at else commission.created_at.date()),
            ])
            for split in commission.splits.all():
                if filters.get('status') and split.status != filters['status']:
                    continue
                recipient = split.agent or split.producer
                rows.append([
                    split.get_party_type_display(),
                    recipient.name,
                    commission.policy.number,
                    _money(split.amount),
                    split.get_status_display(),
                    _date(split.paid_at.date() if split.paid_at else split.created_at.date()),
                ])
        return {
            'title': REPORTS['commissions'],
            'columns': ['Nível', 'Beneficiário', 'Apólice', 'Valor (R$)', 'Situação', 'Data'],
            'rows': rows,
            'summary': [
                ('Comissões da corretora (R$)', _money(totals)),
                ('Lançamentos', str(len(rows))),
            ],
            'note': 'Os valores da corretora e os repasses são apresentados em linhas separadas.',
        }

    splits = _base_queryset(
        CommissionSplit,
        user,
        filters,
        prefix='commission__policy__',
        date_field='commission__created_at__date',
    ).select_related(
        'commission__policy', 'agent', 'producer'
    )
    splits = _status(splits, filters, CommissionSplit)
    total = Decimal('0.00')
    for split in splits:
        recipient = split.agent or split.producer
        total += split.amount
        rows.append([
            split.get_party_type_display(),
            recipient.name,
            split.commission.policy.number,
            _money(split.amount),
            split.get_status_display(),
            _date(split.paid_at.date() if split.paid_at else split.created_at.date()),
        ])
    return {
        'title': REPORTS['commissions'],
        'columns': ['Nível', 'Beneficiário', 'Apólice', 'Repasse (R$)', 'Situação', 'Data'],
        'rows': rows,
        'summary': [
            ('Meus repasses no recorte (R$)', _money(total)),
            ('Lançamentos visíveis', str(len(rows))),
        ],
        'note': 'Este relatório exibe somente repasses associados ao seu papel; os valores da corretora não são expostos.',
    }


def _claim_report(user, filters):
    """Aggregate visible claims by status, branch, and insurer."""
    claims = _base_queryset(
        Claim,
        user,
        filters,
        prefix='policy__',
        date_field='occurrence_date',
    ).select_related('policy__branch', 'policy__insurance_company')
    claims = _status(claims, filters, Claim)
    grouped = claims.order_by().values(
        'status', 'policy__branch__name', 'policy__insurance_company__name'
    ).annotate(
        claims=Count('pk'),
        estimated=Sum('estimated_amount'),
        approved=Sum('approved_amount'),
    ).order_by('status', 'policy__branch__name')
    labels = dict(Claim.Status.choices)
    rows = [
        [
            labels[row['status']],
            row['policy__branch__name'],
            row['policy__insurance_company__name'],
            str(row['claims']),
            _money(row['estimated']),
            _money(row['approved']),
        ]
        for row in grouped
    ]
    return {
        'title': REPORTS['claims'],
        'columns': [
            'Situação', 'Ramo', 'Seguradora', 'Sinistros',
            'Estimado (R$)', 'Aprovado (R$)',
        ],
        'rows': rows,
        'summary': [
            ('Sinistros', str(sum(row['claims'] for row in grouped))),
            ('Valor estimado (R$)', _money(sum(
                (row['estimated'] or Decimal('0.00') for row in grouped),
                Decimal('0.00'),
            ))),
            ('Valor aprovado (R$)', _money(sum(
                (row['approved'] or Decimal('0.00') for row in grouped),
                Decimal('0.00'),
            ))),
        ],
        'note': 'Sinistros e valores são limitados às apólices que o seu papel pode consultar.',
    }


def _renewal_report(user, filters):
    """Combine scheduled renewals with active policies due within 30 days."""
    renewals = _base_queryset(
        Renewal,
        user,
        filters,
        prefix='policy__',
        date_field='renewal_date',
    ).select_related('policy__client', 'policy__insurance_company')
    renewals = _status(renewals, filters, Renewal)
    rows = [
        [
            'Renovação',
            renewal.policy.number,
            renewal.policy.client.name,
            _date(renewal.renewal_date),
            renewal.get_status_display(),
            _money(renewal.new_premium),
        ]
        for renewal in renewals.order_by('renewal_date', 'pk')
    ]

    today = timezone.localdate()
    due_policies = _base_queryset(
        Policy,
        user,
        filters,
        date_field='end_date',
    ).filter(
        status=Policy.Status.ACTIVE,
        start_date__lte=today,
        end_date__gte=today,
        end_date__lte=today + timedelta(days=30),
    ).select_related('client')
    selected_status = filters.get('status')
    if selected_status:
        if selected_status not in Policy.Status.values:
            due_policies = due_policies.none()
        else:
            due_policies = due_policies.filter(status=selected_status)
    rows.extend([
        [
            'Vencimento próximo',
            policy.number,
            policy.client.name,
            _date(policy.end_date),
            'A vencer',
            _money(policy.premium),
        ]
        for policy in due_policies.order_by('end_date', 'pk')
    ])
    return {
        'title': REPORTS['renewals'],
        'columns': [
            'Tipo', 'Apólice', 'Cliente', 'Data', 'Situação', 'Prêmio (R$)'
        ],
        'rows': rows,
        'summary': [
            ('Renovações', str(renewals.count())),
            ('Apólices a vencer em 30 dias', str(due_policies.count())),
        ],
        'note': 'Vencimentos próximos consideram apólices ativas com fim de vigência entre hoje e os próximos 30 dias.',
    }


def _funnel_report(user, filters):
    """Build the current snapshot of the selected brokerage pipeline."""
    pipelines = Pipeline.objects.filter(
        brokerage_id=user.brokerage_id
    ).order_by('-is_default', 'name', 'pk')
    pipeline = pipelines.first()
    if pipeline is None:
        return {
            'title': REPORTS['funnel'],
            'columns': [
                'Etapa', 'Negociações', 'Valor estimado (R$)',
                'Conversão da etapa anterior',
            ],
            'rows': [],
            'summary': [('Negociações visíveis', '0')],
            'note': 'Ainda não há um pipeline configurado para esta corretora.',
        }

    deals = _base_queryset(
        Deal, user, filters, date_field='created_at__date'
    ).filter(stage__pipeline=pipeline).select_related('stage')
    status = filters.get('status')
    if status in ('won', 'lost', 'open'):
        deals = deals.filter(
            stage__is_won=(status == 'won') if status != 'open' else False,
            stage__is_lost=(status == 'lost') if status != 'open' else False,
        )
    stages = pipeline.stages.filter(
        brokerage_id=user.brokerage_id
    ).order_by('order', 'pk')
    grouped = {
        row['stage_id']: row
        for row in deals.order_by().values('stage_id').annotate(
            count=Count('pk'),
            value=Sum('value'),
        )
    }
    total = deals.count()
    conversion_rates = stage_conversion_rates(
        user, pipeline, deals, filters
    )
    rows = []
    for stage in stages:
        data = grouped.get(stage.pk, {})
        count = data.get('count', 0)
        rows.append([
            stage.name,
            str(count),
            _money(data.get('value')),
            conversion_rates.get(stage.pk, '—'),
        ])
    return {
        'title': REPORTS['funnel'],
        'columns': [
            'Etapa', 'Negociações', 'Valor estimado (R$)',
            'Conversão da etapa anterior',
        ],
        'rows': rows,
        'summary': [('Negociações visíveis', str(total))],
        'note': (
            'A conversão conta negociações distintas que avançaram diretamente '
            'da etapa anterior. Registros criados antes do histórico de etapas '
            'continuam nas contagens, mas não têm taxa histórica calculável.'
        ),
    }


REPORT_BUILDERS = {
    'clients': _client_report,
    'production': _production_report,
    'premiums': _premium_report,
    'commissions': _commission_report,
    'claims': _claim_report,
    'renewals': _renewal_report,
    'funnel': _funnel_report,
}


def get_report_data(slug, user, filters):
    """Return one report's filtered columns, rows, and summary values."""
    if slug not in REPORT_BUILDERS:
        raise KeyError(slug)
    return REPORT_BUILDERS[slug](user, filters)


def get_filter_labels(filters, form):
    """Describe only the selected filters for visible report and PDF headers."""
    labels = []
    for field, label in (
        ('date_from', 'De'),
        ('date_to', 'Até'),
        ('insurer', 'Seguradora'),
        ('branch', 'Ramo'),
        ('agent', 'Agente'),
        ('producer', 'Produtor'),
        ('status', 'Situação'),
    ):
        value = filters.get(field)
        if not value:
            continue
        if field in ('insurer', 'branch', 'agent', 'producer'):
            value = str(value)
        elif field.startswith('date_'):
            value = value.strftime('%d/%m/%Y')
        else:
            value = dict(form.fields[field].choices).get(value, value)
        labels.append(f'{label}: {value}')
    return labels or ['Sem filtros adicionais']
