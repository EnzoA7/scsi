"""Proposal workflows, including nested item editing and policy conversion."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import ProtectedError, Q
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils.dateparse import parse_date
from django.views import View
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from base.attachments import get_attachment_context
from coverages.models import Coverage, CoveredItem
from insurers.models import Branch, InsuranceCompany
from policies.models import Policy

from .forms import CoverageFormSet, CoveredItemFormSet, ProposalForm
from .models import Proposal


def _editable_by(user, record):
    """Return whether the user may edit or delete the supplied record."""
    return (
        user.is_superuser
        or user.role == 'owner'
        or record.created_by_id == user.pk
        or (record.agent_id and record.agent.user_id == user.pk)
        or (record.producer_id and record.producer.user_id == user.pk)
        or (
            record.producer_id
            and record.producer.agent_id
            and record.producer.agent.user_id == user.pk
        )
    )


def _build_item_editor(request, proposal):
    """Build nested item and coverage formsets for the current request."""
    data = request.POST if request.method == 'POST' else None
    item_formset = CoveredItemFormSet(
        data=data, instance=proposal, prefix='items'
    )
    coverage_formsets = []
    for index, item_form in enumerate(item_formset.forms):
        coverage_formset = CoverageFormSet(
            data=data,
            instance=item_form.instance,
            prefix=f'coverage-{index}',
        )
        item_form.coverage_formset = coverage_formset
        coverage_formsets.append(coverage_formset)
    empty_item_form = item_formset.empty_form
    empty_item_form.prefix = 'items-__item__'
    empty_coverage_formset = CoverageFormSet(
        instance=CoveredItem(), prefix='coverage-__item__'
    )
    empty_item_form.coverage_formset = empty_coverage_formset
    return item_formset, coverage_formsets, empty_item_form, empty_coverage_formset


def _item_editor_is_valid(item_formset, coverage_formsets):
    """Validate item and coverage formsets, ignoring deleted rows."""
    items_valid = item_formset.is_valid()
    coverages_valid = True
    for item_form, coverage_formset in zip(item_formset.forms, coverage_formsets):
        if item_formset.can_delete and item_formset._should_delete_form(item_form):
            continue
        if not coverage_formset.is_valid():
            coverages_valid = False
    return items_valid and coverages_valid


def _save_item_editor(request, proposal, item_formset, coverage_formsets):
    """Persist changed items and coverages under the proposal's brokerage."""
    for item_form, coverage_formset in zip(item_formset.forms, coverage_formsets):
        if item_formset.can_delete and item_form.cleaned_data.get('DELETE'):
            if item_form.instance.pk:
                item_form.instance.delete()
            continue
        if not item_form.has_changed() and not item_form.instance.pk:
            continue
        item = item_form.instance
        if item_form.has_changed():
            item = item_form.save(commit=False)
            item.proposal = proposal
            item.policy = None
            item.brokerage = proposal.brokerage
            item.save()

        coverage_formset.instance = item
        for coverage_form in coverage_formset.forms:
            if coverage_formset.can_delete and coverage_form.cleaned_data.get('DELETE'):
                if coverage_form.instance.pk:
                    coverage_form.instance.delete()
                continue
            if not coverage_form.has_changed():
                continue
            coverage = coverage_form.save(commit=False)
            coverage.covered_item = item
            coverage.brokerage = proposal.brokerage
            coverage.save()


class ProposalListView(LoginRequiredMixin, ListView):
    """Search and filter proposals visible to the current user."""

    model = Proposal
    template_name = 'proposals/proposal_list.html'
    context_object_name = 'proposals'
    paginate_by = 25

    def get_queryset(self):
        """Filter proposals by tenant, search text, status, and date range."""
        queryset = Proposal.objects.for_user(self.request.user).select_related(
            'client', 'insurance_company', 'branch', 'agent', 'producer__agent',
            'created_by'
        )
        query = self.request.GET.get('q', '').strip()
        status = self.request.GET.get('status', '')
        branch = self.request.GET.get('branch', '')
        insurer = self.request.GET.get('insurer', '')
        date_from = self.request.GET.get('date_from', '')
        date_to = self.request.GET.get('date_to', '')
        if query:
            queryset = queryset.filter(
                Q(number__icontains=query)
                | Q(client__name__icontains=query)
                | Q(insurance_company__name__icontains=query)
            )
        if status in Proposal.Status.values:
            queryset = queryset.filter(status=status)
        if branch.isdigit():
            queryset = queryset.filter(branch_id=branch)
        if insurer.isdigit():
            queryset = queryset.filter(insurance_company_id=insurer)
        parsed_from = parse_date(date_from) if date_from else None
        parsed_to = parse_date(date_to) if date_to else None
        if parsed_from:
            queryset = queryset.filter(created_at__date__gte=parsed_from)
        if parsed_to:
            queryset = queryset.filter(created_at__date__lte=parsed_to)
        return queryset

    def get_context_data(self, **kwargs):
        """Provide filter state and tenant-visible related choices."""
        context = super().get_context_data(**kwargs)
        context.update({
            'query': self.request.GET.get('q', '').strip(),
            'selected_status': self.request.GET.get('status', ''),
            'selected_branch': self.request.GET.get('branch', ''),
            'selected_insurer': self.request.GET.get('insurer', ''),
            'date_from': self.request.GET.get('date_from', ''),
            'date_to': self.request.GET.get('date_to', ''),
            'statuses': Proposal.Status.choices,
            'branches': Branch.objects.for_user(self.request.user).order_by('name'),
            'insurers': InsuranceCompany.objects.for_user(self.request.user).order_by('name'),
            'can_create': bool(self.request.user.brokerage_id),
            'proposal_create_url': reverse('proposals:create'),
            'can_manage': self.request.user.role == 'owner'
            or self.request.user.is_superuser,
        })
        return context


class ProposalFormMixin:
    """Share tenant ownership and nested item editing across proposal forms."""

    model = Proposal
    form_class = ProposalForm
    template_name = 'proposals/proposal_form.html'

    def get_form_kwargs(self):
        """Pass the signed-in user to the form for tenant-scoped choices."""
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def _item_editor(self):
        """Build the nested formsets once and reuse them for the request."""
        if not hasattr(self, '_proposal_item_editor'):
            proposal = self.object or Proposal(
                brokerage_id=self.request.user.brokerage_id
            )
            self._proposal_item_editor = _build_item_editor(self.request, proposal)
        return self._proposal_item_editor

    def get_context_data(self, **kwargs):
        """Add nested item and coverage formsets to the page context."""
        context = super().get_context_data(**kwargs)
        (
            context['item_formset'],
            context['coverage_formsets'],
            context['empty_item_form'],
            context['empty_coverage_formset'],
        ) = self._item_editor()
        return context

    def form_valid(self, form):
        """Save the proposal and nested data atomically for its tenant."""
        if not self.request.user.brokerage_id:
            raise PermissionDenied
        item_formset, coverage_formsets, _, _ = self._item_editor()
        if not _item_editor_is_valid(item_formset, coverage_formsets):
            return self.form_invalid(form)

        with transaction.atomic():
            form.instance.brokerage = self.request.user.brokerage
            if not form.instance.pk:
                form.instance.created_by = self.request.user
            self.object = form.save()
            item_formset.instance = self.object
            _save_item_editor(
                self.request, self.object, item_formset, coverage_formsets
            )
        messages.success(self.request, 'Proposta salva com sucesso.')
        return HttpResponseRedirect(self.get_success_url())

    def get_success_url(self):
        """Return the detail page for the saved proposal."""
        return reverse('proposals:detail', kwargs={'pk': self.object.pk})


class ProposalCreateView(LoginRequiredMixin, ProposalFormMixin, CreateView):
    """Create a proposal and its nested insured items and coverages."""

    pass


class ProposalUpdateView(LoginRequiredMixin, ProposalFormMixin, UpdateView):
    """Update a proposal that has not yet been converted into a policy."""

    def get_queryset(self):
        """Exclude converted proposals from the update workflow."""
        return Proposal.objects.for_user(self.request.user).exclude(
            status=Proposal.Status.CONVERTED
        )


class ProposalDetailView(LoginRequiredMixin, DetailView):
    """Display a proposal and determine whether it can be converted."""

    model = Proposal
    template_name = 'proposals/proposal_detail.html'
    context_object_name = 'proposal'

    def get_queryset(self):
        """Load the proposal and nested records within the user's scope."""
        return Proposal.objects.for_user(self.request.user).select_related(
            'client', 'insurance_company', 'branch', 'agent', 'producer', 'created_by'
        ).prefetch_related('covered_items__coverages')

    def get_context_data(self, **kwargs):
        """Expose edit and policy-generation eligibility to the template."""
        context = super().get_context_data(**kwargs)
        proposal = self.object
        policy = Policy.objects.filter(proposal=proposal).first()
        context.update({
            'can_edit': _editable_by(self.request.user, proposal)
            and proposal.status != Proposal.Status.CONVERTED,
            'can_generate_policy': (
                _editable_by(self.request.user, proposal)
                and proposal.status == Proposal.Status.APPROVED
                and proposal.start_date is not None
                and proposal.end_date is not None
                and policy is None
            ),
            'missing_dates': not proposal.start_date or not proposal.end_date,
            'generated_policy': policy,
        })
        context.update(get_attachment_context(self.request.user, proposal))
        return context


class ProposalDeleteView(LoginRequiredMixin, DeleteView):
    """Delete unconverted proposals while preserving linked policy records."""

    model = Proposal
    template_name = 'proposals/proposal_confirm_delete.html'
    success_url = reverse_lazy('proposals:list')

    def get_queryset(self):
        """Exclude converted proposals while enforcing tenant scope."""
        return Proposal.objects.for_user(self.request.user).exclude(
            status=Proposal.Status.CONVERTED
        )

    def post(self, request, *args, **kwargs):
        """Report protected deletion failures caused by linked policies."""
        self.object = self.get_object()
        try:
            return super().post(request, *args, **kwargs)
        except ProtectedError:
            messages.error(request, 'Esta proposta está vinculada a uma apólice e não pode ser excluída.')
            return redirect('proposals:detail', pk=self.object.pk)

    def form_valid(self, form):
        """Show confirmation after the proposal has been deleted."""
        response = super().form_valid(form)
        messages.success(self.request, 'Proposta excluída com sucesso.')
        return response


class GeneratePolicyView(LoginRequiredMixin, View):
    """Convert an approved proposal and copy its insured items to a policy."""

    def post(self, request, *args, **kwargs):
        """Lock and convert the proposal once, copying nested coverage data."""
        with transaction.atomic():
            proposal = get_object_or_404(
                Proposal.objects.for_user(request.user).select_for_update(),
                pk=kwargs['pk'],
            )
            existing_policy = Policy.objects.filter(proposal=proposal).first()
            if existing_policy:
                proposal.status = Proposal.Status.CONVERTED
                proposal.save(update_fields=('status', 'updated_at'))
                policy = existing_policy
            elif proposal.status != Proposal.Status.APPROVED:
                messages.error(request, 'Somente propostas aprovadas podem gerar uma apólice.')
                return redirect('proposals:detail', pk=proposal.pk)
            elif not proposal.start_date or not proposal.end_date:
                messages.error(request, 'Informe as datas de início e fim da vigência antes de gerar a apólice.')
                return redirect('proposals:update', pk=proposal.pk)
            else:
                policy = Policy.objects.create(
                    brokerage=proposal.brokerage,
                    proposal=proposal,
                    client=proposal.client,
                    insurance_company=proposal.insurance_company,
                    branch=proposal.branch,
                    agent=proposal.agent,
                    producer=proposal.producer,
                    premium=proposal.base_premium,
                    commission_rate=proposal.commission_rate,
                    start_date=proposal.start_date,
                    end_date=proposal.end_date,
                    status=Policy.Status.ACTIVE,
                    created_by=proposal.created_by,
                )
                for covered_item in proposal.covered_items.prefetch_related('coverages'):
                    policy_item = CoveredItem.objects.create(
                        brokerage=proposal.brokerage,
                        policy=policy,
                        item_type=covered_item.item_type,
                        title=covered_item.title,
                        description=covered_item.description,
                        insured_value=covered_item.insured_value,
                        attributes=covered_item.attributes,
                    )
                    Coverage.objects.bulk_create([
                        Coverage(
                            brokerage=proposal.brokerage,
                            covered_item=policy_item,
                            name=coverage.name,
                            description=coverage.description,
                            insured_amount=coverage.insured_amount,
                        )
                        for coverage in covered_item.coverages.all()
                    ])
                proposal.status = Proposal.Status.CONVERTED
                proposal.save(update_fields=('status', 'updated_at'))

        messages.success(
            request,
            f'Apólice {policy.number} gerada. A comissão da corretora foi registrada.',
        )
        return redirect('policies:detail', pk=policy.pk)
