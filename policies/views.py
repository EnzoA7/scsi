"""List, detail, and lifecycle views for tenant-scoped insurance policies."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import ProtectedError, Q
from django.http import HttpResponseRedirect
from django.shortcuts import redirect
from django.urls import reverse, reverse_lazy
from django.utils.dateparse import parse_date
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from base.attachments import get_attachment_context
from insurers.models import Branch, InsuranceCompany

from .forms import PolicyForm
from .models import Policy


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


class PolicyListView(LoginRequiredMixin, ListView):
    """Search and filter policies visible to the current user."""

    model = Policy
    template_name = 'policies/policy_list.html'
    context_object_name = 'policies'
    paginate_by = 25

    def get_queryset(self):
        """Filter tenant policies by the submitted search criteria."""
        queryset = Policy.objects.for_user(self.request.user).select_related(
            'proposal', 'client', 'insurance_company', 'branch', 'agent',
            'producer__agent', 'created_by'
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
        if status in Policy.Status.values:
            queryset = queryset.filter(status=status)
        if branch.isdigit():
            queryset = queryset.filter(branch_id=branch)
        if insurer.isdigit():
            queryset = queryset.filter(insurance_company_id=insurer)
        parsed_from = parse_date(date_from) if date_from else None
        parsed_to = parse_date(date_to) if date_to else None
        if parsed_from:
            queryset = queryset.filter(end_date__gte=parsed_from)
        if parsed_to:
            queryset = queryset.filter(start_date__lte=parsed_to)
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
            'statuses': Policy.Status.choices,
            'branches': Branch.objects.for_user(self.request.user).order_by('name'),
            'insurers': InsuranceCompany.objects.for_user(self.request.user).order_by('name'),
            'can_create': bool(self.request.user.brokerage_id),
        })
        return context


class PolicyFormMixin:
    """Share policy form setup and brokerage ownership across write views."""

    model = Policy
    form_class = PolicyForm
    template_name = 'policies/policy_form.html'

    def get_form_kwargs(self):
        """Pass the signed-in user to the form for tenant-scoped choices."""
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def form_valid(self, form):
        """Bind the policy to its brokerage and record its creator."""
        if not self.request.user.brokerage_id:
            raise PermissionDenied
        form.instance.brokerage = self.request.user.brokerage
        if not form.instance.pk:
            form.instance.created_by = self.request.user
        self.object = form.save()
        messages.success(self.request, 'Apólice salva com sucesso.')
        return HttpResponseRedirect(self.get_success_url())

    def get_success_url(self):
        """Return the detail page for the saved policy."""
        return reverse('policies:detail', kwargs={'pk': self.object.pk})


class PolicyCreateView(LoginRequiredMixin, PolicyFormMixin, CreateView):
    """Create a policy for the current user's brokerage."""

    pass


class PolicyUpdateView(LoginRequiredMixin, PolicyFormMixin, UpdateView):
    """Update a policy visible to the signed-in user."""

    def get_queryset(self):
        """Restrict updates to policies visible to the signed-in user."""
        return Policy.objects.for_user(self.request.user)


class PolicyDetailView(LoginRequiredMixin, DetailView):
    """Display a policy and calculate whether the user can manage it."""

    model = Policy
    template_name = 'policies/policy_detail.html'
    context_object_name = 'policy'

    def get_queryset(self):
        """Load the policy and related data within the user's scope."""
        return Policy.objects.for_user(self.request.user).select_related(
            'proposal', 'client', 'insurance_company', 'branch', 'agent',
            'producer__agent', 'created_by'
        ).prefetch_related(
            'covered_items__coverages', 'claims', 'endorsements', 'renewals'
        )

    def get_context_data(self, **kwargs):
        """Provide edit and delete capabilities for the current policy."""
        context = super().get_context_data(**kwargs)
        context['can_edit'] = _editable_by(self.request.user, self.object)
        context['can_delete'] = _editable_by(self.request.user, self.object)
        context.update(
            get_attachment_context(self.request.user, self.object)
        )
        return context


class PolicyDeleteView(LoginRequiredMixin, DeleteView):
    """Delete a policy while preserving proposal status consistency."""

    model = Policy
    template_name = 'policies/policy_confirm_delete.html'
    success_url = reverse_lazy('policies:list')

    def get_queryset(self):
        """Restrict deletion to policies visible to the signed-in user."""
        return Policy.objects.for_user(self.request.user)

    def post(self, request, *args, **kwargs):
        """Report protected deletion failures without deleting the policy."""
        self.object = self.get_object()
        try:
            return super().post(request, *args, **kwargs)
        except ProtectedError:
            messages.error(request, 'Esta apólice possui registros vinculados e não pode ser excluída.')
            return redirect('policies:detail', pk=self.object.pk)

    def form_valid(self, form):
        """Restore the source proposal to approved after policy deletion."""
        proposal = self.object.proposal if self.object.proposal_id else None
        response = super().form_valid(form)
        if proposal:
            proposal.status = proposal.Status.APPROVED
            proposal.save(update_fields=('status', 'updated_at'))
        messages.success(self.request, 'Apólice excluída com sucesso.')
        return response
