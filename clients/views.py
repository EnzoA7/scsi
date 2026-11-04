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

from .forms import ClientForm
from .models import Client, normalize_document


class ClientListView(LoginRequiredMixin, ListView):
    model = Client
    template_name = 'clients/client_list.html'
    context_object_name = 'clients'
    paginate_by = 25

    def get_queryset(self):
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
        context = super().get_context_data(**kwargs)
        context['query'] = self.request.GET.get('q', '').strip()
        context['selected_type'] = self.request.GET.get('type', '')
        context['client_type_choices'] = Client.Type.choices
        context['clients_create_url'] = reverse('clients:create')
        return context


class ClientFormMixin:
    model = Client
    form_class = ClientForm
    template_name = 'clients/client_form.html'

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        if self.request.user.brokerage_id:
            form.instance.brokerage = self.request.user.brokerage
        if not form.instance.pk:
            form.instance.created_by = self.request.user
        return form

    def form_valid(self, form):
        if self.request.user.brokerage_id is None:
            raise PermissionDenied
        if not form.instance.pk:
            form.instance.created_by = self.request.user
        form.instance.brokerage = self.request.user.brokerage
        response = super().form_valid(form)
        messages.success(self.request, 'Cliente salvo com sucesso.')
        return response

    def get_success_url(self):
        return reverse('clients:detail', kwargs={'pk': self.object.pk})


class ClientCreateView(LoginRequiredMixin, ClientFormMixin, CreateView):
    pass


class ClientDetailView(LoginRequiredMixin, DetailView):
    model = Client
    template_name = 'clients/client_detail.html'
    context_object_name = 'client'

    def get_queryset(self):
        return Client.objects.for_user(self.request.user).select_related('created_by')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['can_edit'] = (
            bool(self.request.user.brokerage_id)
            and (
                self.object.created_by_id == self.request.user.pk
                or self.request.user.role == 'owner'
            )
        )
        return context


class ClientUpdateView(LoginRequiredMixin, ClientFormMixin, UpdateView):
    def get_queryset(self):
        return Client.objects.for_user(self.request.user)


class ProtectedClientDeleteMixin:
    def post(self, request, *args, **kwargs):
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
        response = super().form_valid(form)
        messages.success(self.request, 'Cliente excluído com sucesso.')
        return response


class ClientDeleteView(
    LoginRequiredMixin, ProtectedClientDeleteMixin, DeleteView
):
    model = Client
    template_name = 'clients/client_confirm_delete.html'
    success_url = reverse_lazy('clients:list')

    def get_queryset(self):
        return Client.objects.for_user(self.request.user)
