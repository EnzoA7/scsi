"""Read-only LangChain tools restricted to one brokerage."""

import json

from django.db.models import Count, Q, Sum


TOOL_RESULT_LIMIT = 25


def _json_result(value):
    """Serialize tool output without exposing Python-only ORM value types."""
    return json.dumps(value, ensure_ascii=False, default=str)


def _search_filter(query, *fields):
    """Build a bounded text search over explicitly selected model fields."""
    expression = Q()
    for field in fields:
        expression |= Q(**{f'{field}__icontains': query})
    return expression


def _records(queryset, fields):
    """Return a small, explicit set of model values for an AI tool."""
    return list(queryset.values(*fields)[:TOOL_RESULT_LIMIT])


def build_tenant_tools(brokerage_id):
    """Build safe database tools whose tenant scope cannot be model-selected."""
    from langchain_core.tools import tool

    from base.models import Attachment
    from claims.models import Claim
    from clients.models import Client
    from commissions.models import Commission
    from crm.models import Deal
    from endorsements.models import Endorsement
    from policies.models import Policy
    from proposals.models import Proposal
    from renewals.models import Renewal

    @tool
    def search_clients(query: str = '') -> str:
        """Search this brokerage's clients by name or document number."""
        queryset = Client.objects.filter(brokerage_id=brokerage_id)
        if query:
            queryset = queryset.filter(
                _search_filter(query, 'name', 'document')
            )
        return _json_result(_records(
            queryset.order_by('name'),
            ('name', 'client_type', 'created_at'),
        ))

    @tool
    def search_policies(query: str = '') -> str:
        """Search policies by number, client, insurer, status, or branch."""
        queryset = Policy.objects.filter(
            brokerage_id=brokerage_id
        ).select_related('client', 'insurance_company', 'branch')
        if query:
            queryset = queryset.filter(
                _search_filter(
                    query,
                    'number',
                    'client__name',
                    'insurance_company__name',
                    'branch__name',
                    'status',
                )
            )
        return _json_result(_records(
            queryset.order_by('-start_date'),
            (
                'number',
                'client__name',
                'insurance_company__name',
                'branch__name',
                'status',
                'premium',
                'commission_amount',
                'start_date',
                'end_date',
            ),
        ))

    @tool
    def search_proposals(query: str = '') -> str:
        """Search proposals by number, client, insurer, branch, or status."""
        queryset = Proposal.objects.filter(
            brokerage_id=brokerage_id
        ).select_related('client', 'insurance_company', 'branch')
        if query:
            queryset = queryset.filter(
                _search_filter(
                    query,
                    'number',
                    'client__name',
                    'insurance_company__name',
                    'branch__name',
                    'status',
                )
            )
        return _json_result(_records(
            queryset.order_by('-created_at'),
            (
                'number',
                'client__name',
                'insurance_company__name',
                'branch__name',
                'status',
                'base_premium',
                'commission_rate',
                'start_date',
                'end_date',
            ),
        ))

    @tool
    def search_claims(query: str = '') -> str:
        """Search claims by claim, policy, client, item, or status."""
        queryset = Claim.objects.filter(
            brokerage_id=brokerage_id
        ).select_related('policy', 'policy__client', 'covered_item')
        if query:
            queryset = queryset.filter(
                _search_filter(
                    query,
                    'number',
                    'policy__number',
                    'policy__client__name',
                    'covered_item__title',
                    'status',
                )
            )
        return _json_result(_records(
            queryset.order_by('-occurrence_date'),
            (
                'number',
                'policy__number',
                'policy__client__name',
                'covered_item__title',
                'status',
                'occurrence_date',
                'estimated_amount',
                'approved_amount',
            ),
        ))

    @tool
    def search_deals(query: str = '') -> str:
        """Search CRM deals by title, client, insurer, or pipeline stage."""
        queryset = Deal.objects.filter(
            brokerage_id=brokerage_id
        ).select_related(
            'client', 'insurance_company', 'branch', 'stage', 'stage__pipeline'
        )
        if query:
            queryset = queryset.filter(
                _search_filter(
                    query,
                    'title',
                    'client__name',
                    'insurance_company__name',
                    'branch__name',
                    'stage__name',
                )
            )
        return _json_result(_records(
            queryset.order_by('-updated_at'),
            (
                'title',
                'client__name',
                'insurance_company__name',
                'branch__name',
                'stage__name',
                'stage__pipeline__name',
                'value',
                'expected_close_date',
                'updated_at',
            ),
        ))

    @tool
    def search_commissions(query: str = '', status: str = '') -> str:
        """Search commissions by policy/client and optionally payment status."""
        queryset = Commission.objects.filter(
            brokerage_id=brokerage_id
        ).select_related('policy', 'policy__client').prefetch_related(
            'splits__agent', 'splits__producer'
        )
        if query:
            queryset = queryset.filter(
                _search_filter(
                    query,
                    'policy__number',
                    'policy__client__name',
                    'status',
                )
            )
        if status in ('pending', 'paid'):
            queryset = queryset.filter(status=status)
        result = []
        for commission in queryset.order_by('-created_at')[:TOOL_RESULT_LIMIT]:
            result.append({
                'policy': commission.policy.number,
                'client': commission.policy.client.name,
                'status': commission.status,
                'base_amount': commission.base_amount,
                'total_amount': commission.total_amount,
                'splits': [
                    {
                        'recipient': (
                            split.agent.name
                            if split.agent_id
                            else split.producer.name
                        ),
                        'party_type': split.party_type,
                        'percent': split.percent,
                        'amount': split.amount,
                        'status': split.status,
                    }
                    for split in commission.splits.all()
                ],
            })
        return _json_result(result)

    @tool
    def search_endorsements(query: str = '') -> str:
        """Search policy endorsements by number, type, or policy number."""
        queryset = Endorsement.objects.filter(
            brokerage_id=brokerage_id
        ).select_related('policy')
        if query:
            queryset = queryset.filter(
                _search_filter(query, 'number', 'kind', 'policy__number')
            )
        return _json_result(_records(
            queryset.order_by('-effective_date'),
            ('number', 'policy__number', 'kind', 'effective_date', 'premium_delta'),
        ))

    @tool
    def search_renewals(status: str = '') -> str:
        """List planned policy renewals, optionally filtering by status."""
        queryset = Renewal.objects.filter(
            brokerage_id=brokerage_id
        ).select_related('policy', 'policy__client')
        if status in ('pending', 'scheduled', 'done', 'canceled'):
            queryset = queryset.filter(status=status)
        return _json_result(_records(
            queryset.order_by('renewal_date'),
            (
                'policy__number',
                'policy__client__name',
                'renewal_date',
                'new_end_date',
                'new_premium',
                'status',
            ),
        ))

    @tool
    def search_attachment_metadata(query: str = '') -> str:
        """Search private attachment metadata without returning file contents."""
        queryset = Attachment.objects.filter(
            brokerage_id=brokerage_id
        ).select_related('content_type')
        if query:
            queryset = queryset.filter(original_name__icontains=query)
        return _json_result(_records(
            queryset.order_by('-created_at'),
            ('content_type__model', 'object_id', 'original_name', 'file_size', 'created_at'),
        ))

    @tool
    def summarize_portfolio() -> str:
        """Return tenant-wide counts and totals for the brokerage portfolio."""
        policies = Policy.objects.filter(brokerage_id=brokerage_id)
        claims = Claim.objects.filter(brokerage_id=brokerage_id)
        proposals = Proposal.objects.filter(brokerage_id=brokerage_id)
        commissions = Commission.objects.filter(brokerage_id=brokerage_id)
        deals = Deal.objects.filter(brokerage_id=brokerage_id)
        return _json_result({
            'clients': Client.objects.filter(
                brokerage_id=brokerage_id
            ).count(),
            'policies': policies.values('status').annotate(
                count=Count('pk'),
                premium_total=Sum('premium'),
            ).order_by('status'),
            'proposals': proposals.values('status').annotate(
                count=Count('pk'),
                premium_total=Sum('base_premium'),
            ).order_by('status'),
            'claims': claims.values('status').annotate(
                count=Count('pk'),
                estimated_total=Sum('estimated_amount'),
            ).order_by('status'),
            'deals': deals.values('stage__name').annotate(
                count=Count('pk'),
                value_total=Sum('value'),
            ).order_by('stage__name'),
            'commissions': commissions.values('status').annotate(
                count=Count('pk'),
                total=Sum('total_amount'),
            ).order_by('status'),
        })

    return [
        search_clients,
        search_policies,
        search_proposals,
        search_claims,
        search_deals,
        search_commissions,
        search_endorsements,
        search_renewals,
        search_attachment_metadata,
        summarize_portfolio,
    ]
