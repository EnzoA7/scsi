"""Tenant-scoped endorsement search, detail, and CRUD views."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import ProtectedError, Q
from django.http import HttpResponseRedirect
from django.shortcuts import redirect
from django.urls import reverse, reverse_lazy
from django.utils.dateparse import parse_date
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from policies.models import Policy

from .forms import EndorsementForm
from .models import Endorsement


def _can_manage(user, endorsement):
    """Return whether the user may change an endorsement on its policy."""
    return (
        user.is_superuser
        or user.role == 'owner'
        or endorsement.policy.created_by_id == user.pk
    )


class EndorsementListView(LoginRequiredMixin, ListView):
    """Search and filter endorsements on policies visible to the user."""

    model = Endorsement
    template_name = 'endorsements/endorsement_list.html'
    context_object_name = 'endorsements'
    paginate_by = 25

    def get_queryset(self):
        """Filter visible endorsements by number, policy, type, and effective date."""
        queryset = Endorsement.objects.for_user(self.request.user).select_related(
            'policy', 'policy__client', 'created_by'
        )
        query = self.request.GET.get('q', '').strip()
        date_from = self.request.GET.get('date_from', '')
        date_to = self.request.GET.get('date_to', '')
        if query:
            queryset = queryset.filter(
                Q(number__icontains=query)
                | Q(kind__icontains=query)
                | Q(policy__number__icontains=query)
                | Q(policy__client__name__icontains=query)
            )
        parsed_from = parse_date(date_from) if date_from else None
        parsed_to = parse_date(date_to) if date_to else None
        if parsed_from:
            queryset = queryset.filter(effective_date__gte=parsed_from)
        if parsed_to:
            queryset = queryset.filter(effective_date__lte=parsed_to)
        return queryset

    def get_context_data(self, **kwargs):
        """Expose current filter values and create capability."""
        context = super().get_context_data(**kwargs)
        context.update({
            'query': self.request.GET.get('q', '').strip(),
            'date_from': self.request.GET.get('date_from', ''),
            'date_to': self.request.GET.get('date_to', ''),
            'can_create': bool(self.request.user.brokerage_id),
        })
        return context


class EndorsementFormMixin:
    """Set tenant ownership and shared behavior for endorsement forms."""

    model = Endorsement
    form_class = EndorsementForm
    template_name = 'endorsements/endorsement_form.html'

    def get_form_kwargs(self):
        """Pass the signed-in user to scope policy choices."""
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def get_initial(self):
        """Preselect a visible policy when opened from a policy detail page."""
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
        """Bind an endorsement to the current brokerage and creating user."""
        if not self.request.user.brokerage_id:
            raise PermissionDenied
        form.instance.brokerage = self.request.user.brokerage
        if not form.instance.pk:
            form.instance.created_by = self.request.user
        self.object = form.save()
        messages.success(self.request, 'Endosso salvo com sucesso.')
        return HttpResponseRedirect(self.get_success_url())

    def get_success_url(self):
        """Return the saved endorsement's detail page."""
        return reverse('endorsements:detail', kwargs={'pk': self.object.pk})


class EndorsementCreateView(LoginRequiredMixin, EndorsementFormMixin, CreateView):
    """Create an endorsement on a visible policy."""

    pass


class EndorsementUpdateView(LoginRequiredMixin, EndorsementFormMixin, UpdateView):
    """Update an endorsement belonging to a visible policy."""

    def get_queryset(self):
        """Restrict updates to endorsements visible to the signed-in user."""
        return Endorsement.objects.for_user(self.request.user)


class EndorsementDetailView(LoginRequiredMixin, DetailView):
    """Display an endorsement and its policy context."""

    model = Endorsement
    template_name = 'endorsements/endorsement_detail.html'
    context_object_name = 'endorsement'

    def get_queryset(self):
        """Load only endorsements visible through the current user's policy scope."""
        return Endorsement.objects.for_user(self.request.user).select_related(
            'policy', 'policy__client', 'created_by'
        )

    def get_context_data(self, **kwargs):
        """Provide edit and delete capability flags."""
        context = super().get_context_data(**kwargs)
        context['can_edit'] = _can_manage(self.request.user, self.object)
        context['can_delete'] = context['can_edit']
        return context


class EndorsementDeleteView(LoginRequiredMixin, DeleteView):
    """Delete a visible endorsement without bypassing protected relationships."""

    model = Endorsement
    template_name = 'endorsements/endorsement_confirm_delete.html'
    success_url = reverse_lazy('endorsements:list')

    def get_queryset(self):
        """Restrict deletion to endorsements visible to the signed-in user."""
        return Endorsement.objects.for_user(self.request.user)

    def post(self, request, *args, **kwargs):
        """Keep protected endorsements intact and report the constraint."""
        self.object = self.get_object()
        try:
            return super().post(request, *args, **kwargs)
        except ProtectedError:
            messages.error(request, 'Este endosso possui registros vinculados e não pode ser excluído.')
            return redirect('endorsements:detail', pk=self.object.pk)

    def form_valid(self, form):
        """Report successful endorsement deletion."""
        response = super().form_valid(form)
        messages.success(self.request, 'Endosso excluído com sucesso.')
        return response
