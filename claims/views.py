"""Tenant-scoped claim search, detail, and lifecycle views."""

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
from policies.models import Policy

from .forms import ClaimForm
from .models import Claim


def _can_manage(user, claim):
    """Return whether the user may change a claim on its visible policy."""
    return (
        user.is_superuser
        or user.role == 'owner'
        or claim.policy.created_by_id == user.pk
    )


class ClaimListView(LoginRequiredMixin, ListView):
    """Search and filter claims attached to policies visible to the user."""

    model = Claim
    template_name = 'claims/claim_list.html'
    context_object_name = 'claims'
    paginate_by = 25

    def get_queryset(self):
        """Filter visible claims by search text, status, and occurrence period."""
        queryset = Claim.objects.for_user(self.request.user).select_related(
            'policy', 'policy__client', 'covered_item', 'created_by'
        )
        query = self.request.GET.get('q', '').strip()
        status = self.request.GET.get('status', '')
        date_from = self.request.GET.get('date_from', '')
        date_to = self.request.GET.get('date_to', '')
        if query:
            queryset = queryset.filter(
                Q(number__icontains=query)
                | Q(policy__number__icontains=query)
                | Q(policy__client__name__icontains=query)
                | Q(covered_item__title__icontains=query)
            )
        if status in Claim.Status.values:
            queryset = queryset.filter(status=status)
        parsed_from = parse_date(date_from) if date_from else None
        parsed_to = parse_date(date_to) if date_to else None
        if parsed_from:
            queryset = queryset.filter(occurrence_date__gte=parsed_from)
        if parsed_to:
            queryset = queryset.filter(occurrence_date__lte=parsed_to)
        return queryset

    def get_context_data(self, **kwargs):
        """Expose filter state and create capability to the list template."""
        context = super().get_context_data(**kwargs)
        context.update({
            'query': self.request.GET.get('q', '').strip(),
            'selected_status': self.request.GET.get('status', ''),
            'date_from': self.request.GET.get('date_from', ''),
            'date_to': self.request.GET.get('date_to', ''),
            'statuses': Claim.Status.choices,
            'can_create': bool(self.request.user.brokerage_id),
        })
        return context


class ClaimFormMixin:
    """Set brokerage ownership and shared behavior for claim forms."""

    model = Claim
    form_class = ClaimForm
    template_name = 'claims/claim_form.html'

    def get_form_kwargs(self):
        """Pass the signed-in user to scope related form choices."""
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def get_initial(self):
        """Preselect a visible policy when the form is opened from its detail page."""
        initial = super().get_initial()
        policy_id = self.request.GET.get('policy', '')
        if (
            getattr(self, 'object', None) is None
            and policy_id.isdigit()
            and Policy.objects.for_user(self.request.user).filter(pk=policy_id).exists()
        ):
            initial['policy'] = policy_id
        return initial

    def form_valid(self, form):
        """Bind a claim and its audit owner to the current brokerage and user."""
        if not self.request.user.brokerage_id:
            raise PermissionDenied
        form.instance.brokerage = self.request.user.brokerage
        if not form.instance.pk:
            form.instance.created_by = self.request.user
        self.object = form.save()
        messages.success(self.request, 'Sinistro salvo com sucesso.')
        return HttpResponseRedirect(self.get_success_url())

    def get_success_url(self):
        """Return the saved claim's detail page."""
        return reverse('claims:detail', kwargs={'pk': self.object.pk})


class ClaimCreateView(LoginRequiredMixin, ClaimFormMixin, CreateView):
    """Create a claim for an insured item on a visible policy."""

    pass


class ClaimUpdateView(LoginRequiredMixin, ClaimFormMixin, UpdateView):
    """Update a claim belonging to a policy visible to the current user."""

    def get_queryset(self):
        """Restrict updates to claims visible to the signed-in user."""
        return Claim.objects.for_user(self.request.user)


class ClaimDetailView(LoginRequiredMixin, DetailView):
    """Display a claim and its policy/item details."""

    model = Claim
    template_name = 'claims/claim_detail.html'
    context_object_name = 'claim'

    def get_queryset(self):
        """Load only claims visible through the user's brokerage and policies."""
        return Claim.objects.for_user(self.request.user).select_related(
            'policy', 'policy__client', 'covered_item', 'created_by'
        )

    def get_context_data(self, **kwargs):
        """Provide edit and delete capability flags for the claim."""
        context = super().get_context_data(**kwargs)
        context['can_edit'] = _can_manage(self.request.user, self.object)
        context['can_delete'] = context['can_edit']
        context.update(
            get_attachment_context(self.request.user, self.object)
        )
        return context


class ClaimDeleteView(LoginRequiredMixin, DeleteView):
    """Delete a visible claim without bypassing protected relationships."""

    model = Claim
    template_name = 'claims/claim_confirm_delete.html'
    success_url = reverse_lazy('claims:list')

    def get_queryset(self):
        """Restrict deletion to claims visible to the signed-in user."""
        return Claim.objects.for_user(self.request.user)

    def post(self, request, *args, **kwargs):
        """Keep protected claims intact and show a user-facing message."""
        self.object = self.get_object()
        try:
            return super().post(request, *args, **kwargs)
        except ProtectedError:
            messages.error(request, 'Este sinistro possui registros vinculados e não pode ser excluído.')
            return redirect('claims:detail', pk=self.object.pk)

    def form_valid(self, form):
        """Report successful claim deletion."""
        response = super().form_valid(form)
        messages.success(self.request, 'Sinistro excluído com sucesso.')
        return response
