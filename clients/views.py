"""List, detail, and form views for tenant-scoped client records."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import ProtectedError, Q
from django.http import HttpResponseRedirect
from django.urls import reverse, reverse_lazy
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    UpdateView,
)

from base.attachments import get_attachment_context
from .forms import ClientForm
from .models import Client, normalize_document


class ClientListView(LoginRequiredMixin, ListView):
    """Search and filter clients visible to the signed-in user."""

    model = Client
    template_name = 'clients/client_list.html'
    context_object_name = 'clients'
    paginate_by = 25

    def get_queryset(self):
        """Filter visible clients by search terms and client type."""
        queryset = Client.objects.for_user(self.request.user)
        query = self.request.GET.get('q', '').strip()
        client_type = self.request.GET.get('type', '')
        if query:
            normalized_document = normalize_document(query)
            search_filter = (
                Q(name__icontains=query)
                | Q(document__icontains=query)
                | Q(email__icontains=query)
                | Q(phone__icontains=query)
            )
            if normalized_document and normalized_document != query:
                search_filter |= Q(document__icontains=normalized_document)
            queryset = queryset.filter(search_filter)
        if client_type in Client.Type.values:
            queryset = queryset.filter(client_type=client_type)
        return queryset.select_related('created_by')

    def get_context_data(self, **kwargs):
        """Provide active filters and the create route to the template."""
        context = super().get_context_data(**kwargs)
        context['query'] = self.request.GET.get('q', '').strip()
        context['selected_type'] = self.request.GET.get('type', '')
        context['client_type_choices'] = Client.Type.choices
        context['clients_create_url'] = reverse('clients:create')
        return context


class ClientFormMixin:
    """Set tenant ownership and shared success behavior for client forms."""

    model = Client
    form_class = ClientForm
    template_name = 'clients/client_form.html'

    def get_form(self, form_class=None):
        """Bind the brokerage and creator to a new client form instance."""
        form = super().get_form(form_class)
        if self.request.user.brokerage_id:
            form.instance.brokerage = self.request.user.brokerage
        if not form.instance.pk:
            form.instance.created_by = self.request.user
        return form

    def form_valid(self, form):
        """Bind a new or updated client to the current user's brokerage."""
        if self.request.user.brokerage_id is None:
            raise PermissionDenied
        if not form.instance.pk:
            form.instance.created_by = self.request.user
        form.instance.brokerage = self.request.user.brokerage
        response = super().form_valid(form)
        messages.success(self.request, 'Cliente salvo com sucesso.')
        return response

    def get_success_url(self):
        """Return the detail page for the saved client."""
        return reverse('clients:detail', kwargs={'pk': self.object.pk})


class ClientCreateView(LoginRequiredMixin, ClientFormMixin, CreateView):
    """Create a client for the signed-in user's brokerage."""

    pass


class ClientDetailView(LoginRequiredMixin, DetailView):
    """Show a client record visible to the current user."""

    model = Client
    template_name = 'clients/client_detail.html'
    context_object_name = 'client'

    def get_queryset(self):
        """Restrict client details to records visible to the signed-in user."""
        return Client.objects.for_user(self.request.user).select_related('created_by')

    def get_context_data(self, **kwargs):
        """Expose whether the current user may edit this client."""
        context = super().get_context_data(**kwargs)
        context['can_edit'] = (
            bool(self.request.user.brokerage_id)
            and (
                self.object.created_by_id == self.request.user.pk
                or self.request.user.role == 'owner'
            )
        )
        context.update(get_attachment_context(self.request.user, self.object))
        return context


class ClientUpdateView(LoginRequiredMixin, ClientFormMixin, UpdateView):
    """Update a client record visible to the signed-in user."""

    def get_queryset(self):
        """Restrict updates to records visible to the signed-in user."""
        return Client.objects.for_user(self.request.user)


class ProtectedClientDeleteMixin:
    """Handle protected-delete failures with a user-facing message."""

    def post(self, request, *args, **kwargs):
        """Keep linked client records intact and report why deletion failed."""
        self.object = self.get_object()
        try:
            return super().post(request, *args, **kwargs)
        except ProtectedError:
            messages.error(
                request,
                'Este cliente possui registros vinculados e não pode ser excluído.',
            )
            return HttpResponseRedirect(self.get_success_url())

    def form_valid(self, form):
        """Report successful deletion after the client record is removed."""
        response = super().form_valid(form)
        messages.success(self.request, 'Cliente excluído com sucesso.')
        return response


class ClientDeleteView(
    LoginRequiredMixin, ProtectedClientDeleteMixin, DeleteView
):
    """Delete a visible client unless protected related records prevent it."""

    model = Client
    template_name = 'clients/client_confirm_delete.html'
    success_url = reverse_lazy('clients:list')

    def get_queryset(self):
        """Restrict deletions to clients visible to the signed-in user."""
        return Client.objects.for_user(self.request.user)
