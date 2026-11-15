"""Tenant-scoped partner directory views and owner-only management actions."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Count, ProtectedError, Q
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.views import View
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from .forms import AgentForm, ProducerForm
from .models import Agent, Producer


class OwnerRequiredMixin(UserPassesTestMixin):
    """Allow partner management only to owners of a brokerage."""

    def test_func(self):
        """Require an owner role or a brokerage-bound platform administrator."""
        user = self.request.user
        return bool(user.brokerage_id) and (
            user.is_superuser or user.role == 'owner'
        )


class TenantQuerysetMixin:
    """Scope generic list and edit views to partner records visible to a user."""

    def get_queryset(self):
        """Return only records in the request user's brokerage and role scope."""
        return self.model.objects.for_user(self.request.user)


class AgentListView(LoginRequiredMixin, TenantQuerysetMixin, ListView):
    """Search and filter agents visible to the signed-in user."""

    model = Agent
    template_name = 'partners/agent_list.html'
    context_object_name = 'agents'
    paginate_by = 25

    def get_queryset(self):
        """Filter visible agents by name, contact, and active state."""
        queryset = super().get_queryset().select_related('user').annotate(
            producer_count=Count('producers')
        ).order_by('name')
        query = self.request.GET.get('q', '').strip()
        status = self.request.GET.get('status', '')
        if query:
            queryset = queryset.filter(
                Q(name__icontains=query)
                | Q(document__icontains=query)
                | Q(email__icontains=query)
                | Q(phone__icontains=query)
            )
        if status in ('active', 'inactive'):
            queryset = queryset.filter(is_active=(status == 'active'))
        return queryset

    def get_context_data(self, **kwargs):
        """Provide active filters and owner management capabilities."""
        context = super().get_context_data(**kwargs)
        context.update({
            'query': self.request.GET.get('q', '').strip(),
            'selected_status': self.request.GET.get('status', ''),
            'can_manage': bool(self.request.user.brokerage_id)
            and (
                self.request.user.role == 'owner'
                or self.request.user.is_superuser
            ),
        })
        return context


class ProducerListView(LoginRequiredMixin, TenantQuerysetMixin, ListView):
    """Search and filter producers visible to the signed-in user."""

    model = Producer
    template_name = 'partners/producer_list.html'
    context_object_name = 'producers'
    paginate_by = 25

    def get_queryset(self):
        """Filter visible producers by agent, contact, and active state."""
        queryset = super().get_queryset().select_related('agent', 'user')
        query = self.request.GET.get('q', '').strip()
        status = self.request.GET.get('status', '')
        agent_id = self.request.GET.get('agent', '')
        if query:
            queryset = queryset.filter(
                Q(name__icontains=query)
                | Q(document__icontains=query)
                | Q(email__icontains=query)
                | Q(agent__name__icontains=query)
            )
        if status in ('active', 'inactive'):
            queryset = queryset.filter(is_active=(status == 'active'))
        if agent_id.isdigit():
            queryset = queryset.filter(agent_id=agent_id)
        return queryset

    def get_context_data(self, **kwargs):
        """Provide filter state and agents available within the user's scope."""
        context = super().get_context_data(**kwargs)
        context.update({
            'query': self.request.GET.get('q', '').strip(),
            'selected_status': self.request.GET.get('status', ''),
            'selected_agent': self.request.GET.get('agent', ''),
            'agents': Agent.objects.for_user(self.request.user).order_by('name'),
            'can_manage': bool(self.request.user.brokerage_id)
            and (
                self.request.user.role == 'owner'
                or self.request.user.is_superuser
            ),
        })
        return context


class PartnerFormMixin:
    """Bind partner forms and records to the signed-in brokerage."""

    def get_form_kwargs(self):
        """Pass the signed-in user for tenant-scoped related choices."""
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def get_form(self, form_class=None):
        """Bind the tenant before ModelForm validation runs."""
        form = super().get_form(form_class)
        form.instance.brokerage = self.request.user.brokerage
        return form

    def form_valid(self, form):
        """Persist a partner under the current user's brokerage."""
        if not self.request.user.brokerage_id:
            raise PermissionDenied
        form.instance.brokerage = self.request.user.brokerage
        response = super().form_valid(form)
        messages.success(self.request, 'Cadastro salvo com sucesso.')
        return response


class AgentCreateView(
    LoginRequiredMixin, OwnerRequiredMixin, PartnerFormMixin, CreateView
):
    """Create an agent for the current brokerage."""

    model = Agent
    form_class = AgentForm
    template_name = 'partners/agent_form.html'

    def get_success_url(self):
        """Return the agent directory after creation."""
        return reverse('partners:agents')


class AgentUpdateView(
    LoginRequiredMixin,
    OwnerRequiredMixin,
    TenantQuerysetMixin,
    PartnerFormMixin,
    UpdateView,
):
    """Update an agent belonging to the owner's brokerage."""

    model = Agent
    form_class = AgentForm
    template_name = 'partners/agent_form.html'

    def get_success_url(self):
        """Return the agent directory after the update."""
        return reverse('partners:agents')


class ProducerCreateView(
    LoginRequiredMixin, OwnerRequiredMixin, PartnerFormMixin, CreateView
):
    """Create a producer for the current brokerage."""

    model = Producer
    form_class = ProducerForm
    template_name = 'partners/producer_form.html'

    def get_success_url(self):
        """Return the producer directory after creation."""
        return reverse('partners:producers')


class ProducerUpdateView(
    LoginRequiredMixin,
    OwnerRequiredMixin,
    TenantQuerysetMixin,
    PartnerFormMixin,
    UpdateView,
):
    """Update a producer belonging to the owner's brokerage."""

    model = Producer
    form_class = ProducerForm
    template_name = 'partners/producer_form.html'

    def get_success_url(self):
        """Return the producer directory after the update."""
        return reverse('partners:producers')


class ProtectedPartnerDeleteMixin:
    """Preserve linked policies, proposals, commissions, and team records."""

    def post(self, request, *args, **kwargs):
        """Keep the partner and show feedback when dependent rows protect it."""
        self.object = self.get_object()
        try:
            return super().post(request, *args, **kwargs)
        except ProtectedError:
            messages.error(
                request,
                'Este parceiro possui vínculos e não pode ser excluído. '
                'Inative o cadastro para impedir novos usos.',
            )
            return HttpResponseRedirect(self.get_success_url())

    def form_valid(self, form):
        """Confirm a partner was removed successfully."""
        response = super().form_valid(form)
        messages.success(self.request, 'Cadastro excluído com sucesso.')
        return response

    def get_context_data(self, **kwargs):
        """Provide a safe return link for the partner confirmation page."""
        context = super().get_context_data(**kwargs)
        context['directory_url'] = self.get_success_url()
        return context


class AgentDeleteView(
    LoginRequiredMixin,
    OwnerRequiredMixin,
    TenantQuerysetMixin,
    ProtectedPartnerDeleteMixin,
    DeleteView,
):
    """Delete an unreferenced agent from the owner's brokerage."""

    model = Agent
    template_name = 'partners/partner_confirm_delete.html'
    success_url = reverse_lazy('partners:agents')


class ProducerDeleteView(
    LoginRequiredMixin,
    OwnerRequiredMixin,
    TenantQuerysetMixin,
    ProtectedPartnerDeleteMixin,
    DeleteView,
):
    """Delete an unreferenced producer from the owner's brokerage."""

    model = Producer
    template_name = 'partners/partner_confirm_delete.html'
    success_url = reverse_lazy('partners:producers')


class PartnerToggleActiveView(LoginRequiredMixin, OwnerRequiredMixin, View):
    """Toggle a partner's active state through a tenant-scoped POST."""

    model = None
    success_route = None
    label = 'Cadastro'

    def post(self, request, *args, **kwargs):
        """Toggle the selected partner and return to its directory."""
        partner = get_object_or_404(
            self.model.objects.for_user(request.user), pk=kwargs['pk']
        )
        partner.is_active = not partner.is_active
        partner.save(update_fields=('is_active', 'updated_at'))
        state = 'ativado' if partner.is_active else 'inativado'
        messages.success(request, f'{self.label} {state} com sucesso.')
        return redirect(self.success_route)


class AgentToggleView(PartnerToggleActiveView):
    """Activate or deactivate an agent."""

    model = Agent
    success_route = 'partners:agents'
    label = 'Agente'


class ProducerToggleView(PartnerToggleActiveView):
    """Activate or deactivate a producer."""

    model = Producer
    success_route = 'partners:producers'
    label = 'Produtor'
