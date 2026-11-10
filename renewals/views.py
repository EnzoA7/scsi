"""Tenant-scoped renewal CRUD and upcoming-policy views."""

from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import ProtectedError, Q
from django.http import HttpResponseRedirect
from django.shortcuts import redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from policies.models import Policy

from .forms import RenewalForm
from .models import Renewal


def _can_manage(user, renewal):
    """Return whether the user may change a renewal on its source policy."""
    return (
        user.is_superuser
        or user.role == 'owner'
        or renewal.policy.created_by_id == user.pk
    )


class RenewalListView(LoginRequiredMixin, ListView):
    """Search and filter renewals for policies visible to the current user."""

    model = Renewal
    template_name = 'renewals/renewal_list.html'
    context_object_name = 'renewals'
    paginate_by = 25

    def get_queryset(self):
        """Filter visible renewals by text, status, and renewal date."""
        queryset = Renewal.objects.for_user(self.request.user).select_related(
            'policy', 'policy__client', 'generated_policy', 'created_by'
        )
        query = self.request.GET.get('q', '').strip()
        status = self.request.GET.get('status', '')
        date_from = self.request.GET.get('date_from', '')
        date_to = self.request.GET.get('date_to', '')
        if query:
            queryset = queryset.filter(
                Q(policy__number__icontains=query)
                | Q(policy__client__name__icontains=query)
                | Q(generated_policy__number__icontains=query)
                | Q(notes__icontains=query)
            )
        if status in Renewal.Status.values:
            queryset = queryset.filter(status=status)
        parsed_from = parse_date(date_from) if date_from else None
        parsed_to = parse_date(date_to) if date_to else None
        if parsed_from:
            queryset = queryset.filter(renewal_date__gte=parsed_from)
        if parsed_to:
            queryset = queryset.filter(renewal_date__lte=parsed_to)
        return queryset

    def get_context_data(self, **kwargs):
        """Expose filter state and renewal capabilities to the template."""
        context = super().get_context_data(**kwargs)
        context.update({
            'query': self.request.GET.get('q', '').strip(),
            'selected_status': self.request.GET.get('status', ''),
            'date_from': self.request.GET.get('date_from', ''),
            'date_to': self.request.GET.get('date_to', ''),
            'statuses': Renewal.Status.choices,
            'can_create': bool(self.request.user.brokerage_id),
        })
        return context


class RenewalPoliciesDueView(LoginRequiredMixin, ListView):
    """List the user's active policies expiring within a selected period."""

    model = Policy
    template_name = 'renewals/policies_due.html'
    context_object_name = 'policies'
    paginate_by = 25
    allowed_periods = (30, 60, 90)

    def get_days(self):
        """Return a supported expiry window, defaulting to 30 days."""
        raw_days = self.request.GET.get('days', '30')
        try:
            days = int(raw_days)
        except (TypeError, ValueError):
            return 30
        return days if days in self.allowed_periods else 30

    def get_queryset(self):
        """Return visible active policies ending within the chosen window."""
        today = timezone.localdate()
        return (
            Policy.objects.for_user(self.request.user)
            .filter(
                status=Policy.Status.ACTIVE,
                end_date__gte=today,
                end_date__lte=today + timedelta(days=self.get_days()),
            )
            .select_related('client', 'insurance_company', 'branch', 'created_by')
            .order_by('end_date', 'pk')
        )

    def get_context_data(self, **kwargs):
        """Expose the selected expiry window and its date boundaries."""
        context = super().get_context_data(**kwargs)
        context.update({
            'days': self.get_days(),
            'periods': self.allowed_periods,
            'today': timezone.localdate(),
            'deadline': timezone.localdate() + timedelta(days=self.get_days()),
        })
        return context


class RenewalFormMixin:
    """Set brokerage ownership and shared behavior for renewal forms."""

    model = Renewal
    form_class = RenewalForm
    template_name = 'renewals/renewal_form.html'

    def get_form_kwargs(self):
        """Pass the signed-in user to scope policy choices."""
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def get_initial(self):
        """Preselect a visible source policy from a renewal action link."""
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
        """Bind the renewal and its creator to the current brokerage."""
        if not self.request.user.brokerage_id:
            raise PermissionDenied
        form.instance.brokerage = self.request.user.brokerage
        if not form.instance.pk:
            form.instance.created_by = self.request.user
        self.object = form.save()
        messages.success(self.request, 'Renovação salva com sucesso.')
        return HttpResponseRedirect(self.get_success_url())

    def get_success_url(self):
        """Return the saved renewal's detail page."""
        return reverse('renewals:detail', kwargs={'pk': self.object.pk})


class RenewalCreateView(LoginRequiredMixin, RenewalFormMixin, CreateView):
    """Create a renewal plan for a visible policy."""

    pass


class RenewalUpdateView(LoginRequiredMixin, RenewalFormMixin, UpdateView):
    """Update a renewal on a policy visible to the current user."""

    def get_queryset(self):
        """Restrict updates to renewals visible to the signed-in user."""
        return Renewal.objects.for_user(self.request.user)


class RenewalDetailView(LoginRequiredMixin, DetailView):
    """Display a renewal with its source and generated policies."""

    model = Renewal
    template_name = 'renewals/renewal_detail.html'
    context_object_name = 'renewal'

    def get_queryset(self):
        """Load renewal relationships within the current user's policy scope."""
        return Renewal.objects.for_user(self.request.user).select_related(
            'policy', 'policy__client', 'generated_policy', 'created_by'
        )

    def get_context_data(self, **kwargs):
        """Provide edit and delete capability flags."""
        context = super().get_context_data(**kwargs)
        context['can_edit'] = _can_manage(self.request.user, self.object)
        context['can_delete'] = context['can_edit']
        return context


class RenewalDeleteView(LoginRequiredMixin, DeleteView):
    """Delete a visible renewal while preserving its protected source policy."""

    model = Renewal
    template_name = 'renewals/renewal_confirm_delete.html'
    success_url = reverse_lazy('renewals:list')

    def get_queryset(self):
        """Restrict deletion to renewals visible to the signed-in user."""
        return Renewal.objects.for_user(self.request.user)

    def post(self, request, *args, **kwargs):
        """Keep protected renewals intact and explain the constraint."""
        self.object = self.get_object()
        try:
            return super().post(request, *args, **kwargs)
        except ProtectedError:
            messages.error(request, 'Esta renovação possui registros vinculados e não pode ser excluída.')
            return redirect('renewals:detail', pk=self.object.pk)

    def form_valid(self, form):
        """Report successful renewal deletion."""
        response = super().form_valid(form)
        messages.success(self.request, 'Renovação excluída com sucesso.')
        return response
