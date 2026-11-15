"""Role-aware commission and partner payout views."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db.models import Prefetch, Q
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views import View
from django.views.generic import ListView

from .models import Commission, CommissionSplit


class OwnerRequiredMixin(UserPassesTestMixin):
    """Allow payment-state changes only to an owner of a brokerage."""

    def test_func(self):
        """Require the owner role and a brokerage association."""
        user = self.request.user
        return bool(user.brokerage_id) and (
            user.is_superuser or user.role == 'owner'
        )


class CommissionListView(LoginRequiredMixin, ListView):
    """List commissions and only those partner splits visible to the user."""

    model = Commission
    template_name = 'commissions/commission_list.html'
    context_object_name = 'commissions'
    paginate_by = 25

    def _filters(self):
        """Return validated list filters from the query string."""
        user = self.request.user
        owner = user.is_superuser or user.role == 'owner'
        allowed_levels = (
            ('all', 'brokerage', 'agent', 'producer')
            if owner
            else ('all', 'agent', 'producer')
            if user.role == 'agent'
            else ('producer',)
        )
        level = self.request.GET.get('level', 'all')
        if level not in allowed_levels:
            level = 'all' if 'all' in allowed_levels else allowed_levels[0]
        status = self.request.GET.get('status', '')
        if status not in Commission.Status.values:
            status = ''
        return {
            'owner': owner,
            'level': level,
            'status': status,
            'query': self.request.GET.get('q', '').strip(),
            'date_from': self.request.GET.get('date_from', ''),
            'date_to': self.request.GET.get('date_to', ''),
            'allowed_levels': allowed_levels,
        }

    def get_queryset(self):
        """Apply tenant, role, level, status, date, and search filters."""
        filters = self._filters()
        level = filters['level']
        parsed_from = parse_date(filters['date_from']) if filters['date_from'] else None
        parsed_to = parse_date(filters['date_to']) if filters['date_to'] else None
        split_queryset = CommissionSplit.objects.for_user(
            self.request.user
        ).select_related(
            'agent', 'producer', 'commission__policy', 'commission__policy__client'
        )
        if level in ('agent', 'producer'):
            split_queryset = split_queryset.filter(party_type=level)
        elif level == 'brokerage':
            split_queryset = split_queryset.none()
        if filters['status']:
            split_queryset = split_queryset.filter(status=filters['status'])
        split_match_queryset = split_queryset
        if filters['query']:
            split_match_queryset = split_match_queryset.filter(
                Q(commission__policy__number__icontains=filters['query'])
                | Q(commission__policy__client__name__icontains=filters['query'])
                | Q(agent__name__icontains=filters['query'])
                | Q(producer__name__icontains=filters['query'])
            )
        if parsed_from:
            split_queryset = split_queryset.filter(
                commission__created_at__date__gte=parsed_from
            )
        if parsed_to:
            split_queryset = split_queryset.filter(
                commission__created_at__date__lte=parsed_to
            )

        queryset = Commission.objects.for_user(self.request.user).select_related(
            'policy', 'policy__client', 'policy__insurance_company'
        )
        if level == 'brokerage':
            if not filters['owner']:
                return queryset.none()
            if filters['status']:
                queryset = queryset.filter(status=filters['status'])
        elif level in ('agent', 'producer') or not filters['owner']:
            queryset = queryset.filter(splits__in=split_queryset)
        elif filters['status']:
            queryset = queryset.filter(
                Q(status=filters['status']) | Q(splits__in=split_queryset)
            )

        if filters['query']:
            policy_matches = (
                Q(policy__number__icontains=filters['query'])
                | Q(policy__client__name__icontains=filters['query'])
                | Q(policy__insurance_company__name__icontains=filters['query'])
            )
            queryset = queryset.filter(
                policy_matches | Q(splits__in=split_match_queryset)
            )
        if parsed_from:
            queryset = queryset.filter(created_at__date__gte=parsed_from)
        if parsed_to:
            queryset = queryset.filter(created_at__date__lte=parsed_to)
        return queryset.distinct().prefetch_related(
            Prefetch('splits', queryset=split_queryset, to_attr='visible_splits')
        )

    def get_context_data(self, **kwargs):
        """Prepare filtered rows without exposing brokerage totals to partners."""
        context = super().get_context_data(**kwargs)
        filters = self._filters()
        commissions = context['commissions']
        for commission in commissions:
            commission.display_splits = list(
                getattr(commission, 'visible_splits', ())
            )
            commission.show_brokerage = (
                filters['owner']
                and filters['level'] in ('all', 'brokerage')
                and (
                    not filters['status']
                    or commission.status == filters['status']
                )
            )
        context.update(filters)
        context['statuses'] = Commission.Status.choices
        context['level_choices'] = [
            (level, {
                'all': 'Todos os níveis',
                'brokerage': 'Corretora',
                'agent': 'Agentes',
                'producer': 'Produtores',
            }[level])
            for level in filters['allowed_levels']
        ]
        return context


class ToggleCommissionPaymentView(
    LoginRequiredMixin, OwnerRequiredMixin, View
):
    """Mark the brokerage's incoming commission as paid or pending."""

    def post(self, request, *args, **kwargs):
        """Toggle the selected commission payment status within the tenant."""
        commission = get_object_or_404(
            Commission.objects.for_user(request.user), pk=kwargs['pk']
        )
        commission.status = (
            Commission.Status.PENDING
            if commission.status == Commission.Status.PAID
            else Commission.Status.PAID
        )
        commission.paid_at = (
            None
            if commission.status == Commission.Status.PENDING
            else timezone.now()
        )
        commission.save(update_fields=('status', 'paid_at', 'updated_at'))
        messages.success(request, 'Situação da comissão atualizada.')
        return redirect('commissions:list')


class ToggleSplitPaymentView(
    LoginRequiredMixin, OwnerRequiredMixin, View
):
    """Mark an agent or producer payout as paid or pending."""

    def post(self, request, *args, **kwargs):
        """Toggle a payout only when it belongs to the owner's brokerage."""
        split = get_object_or_404(
            CommissionSplit.objects.for_user(request.user), pk=kwargs['pk']
        )
        split.status = (
            CommissionSplit.Status.PENDING
            if split.status == CommissionSplit.Status.PAID
            else CommissionSplit.Status.PAID
        )
        split.paid_at = (
            None if split.status == CommissionSplit.Status.PENDING else timezone.now()
        )
        split.save(update_fields=('status', 'paid_at', 'updated_at'))
        messages.success(request, 'Situação do repasse atualizada.')
        return redirect('commissions:list')
