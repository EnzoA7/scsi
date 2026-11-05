"""Tenant-scoped insurer and branch views with owner-only management."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db.models import ProtectedError, Q
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.views import View
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from accounts.validators import normalize_cnpj

from .forms import BranchForm, InsuranceCompanyForm
from .models import Branch, InsuranceCompany


class OwnerRequiredMixin(UserPassesTestMixin):
    """Allow management views only to brokerage owners and platform admins."""

    def test_func(self):
        """Require an owner role or superuser with an associated brokerage."""
        user = self.request.user
        return bool(user.brokerage_id) and (
            user.is_superuser or user.role == 'owner'
        )


class TenantQuerysetMixin:
    """Scope generic views to records visible to the request user."""

    def get_queryset(self):
        """Return the model queryset filtered for the current user."""
        return self.model.objects.for_user(self.request.user)


class CompanyListView(LoginRequiredMixin, TenantQuerysetMixin, ListView):
    """Search and filter insurers visible to the signed-in user."""

    model = InsuranceCompany
    template_name = 'insurers/company_list.html'
    context_object_name = 'companies'
    paginate_by = 25

    def get_queryset(self):
        """Apply the search and active-state filters to visible insurers."""
        queryset = super().get_queryset()
        query = self.request.GET.get('q', '').strip()
        status = self.request.GET.get('status', '')
        if query:
            normalized_cnpj = normalize_cnpj(query)
            search_filter = (
                Q(name__icontains=query)
                | Q(cnpj__icontains=query)
                | Q(contact_name__icontains=query)
                | Q(email__icontains=query)
            )
            if normalized_cnpj and normalized_cnpj != query:
                search_filter |= Q(cnpj__icontains=normalized_cnpj)
            queryset = queryset.filter(search_filter)
        if status in ('active', 'inactive'):
            queryset = queryset.filter(is_active=(status == 'active'))
        return queryset

    def get_context_data(self, **kwargs):
        """Provide search state and management links to the template."""
        context = super().get_context_data(**kwargs)
        context['query'] = self.request.GET.get('q', '').strip()
        context['status'] = self.request.GET.get('status', '')
        context['can_manage'] = bool(self.request.user.brokerage_id) and (
            self.request.user.is_superuser or self.request.user.role == 'owner'
        )
        context['company_create_url'] = reverse('insurers:company_create')
        return context


class CompanyFormMixin:
    """Apply brokerage ownership and success feedback to insurer forms."""

    form_class = InsuranceCompanyForm
    template_name = 'insurers/company_form.html'

    def get_form(self, form_class=None):
        """Bind the current brokerage to the insurer form instance."""
        form = super().get_form(form_class)
        if self.request.user.brokerage_id:
            form.instance.brokerage = self.request.user.brokerage
        return form

    def form_valid(self, form):
        """Save the insurer in the user's brokerage and confirm success."""
        if self.request.user.brokerage_id:
            form.instance.brokerage = self.request.user.brokerage
        response = super().form_valid(form)
        messages.success(self.request, 'Seguradora salva com sucesso.')
        return response

    def get_success_url(self):
        """Return the insurer list after a successful create or update."""
        return reverse('insurers:company_list')


class CompanyCreateView(
    LoginRequiredMixin, OwnerRequiredMixin, CompanyFormMixin, CreateView
):
    """Create a new insurer for the owner's brokerage."""

    model = InsuranceCompany


class CompanyUpdateView(
    LoginRequiredMixin,
    OwnerRequiredMixin,
    TenantQuerysetMixin,
    CompanyFormMixin,
    UpdateView,
):
    """Update an insurer visible to the current brokerage owner."""

    model = InsuranceCompany


class ProtectedDeleteMixin:
    """Convert protected-delete database errors into a friendly response."""

    def post(self, request, *args, **kwargs):
        """Preserve linked records and show an error if deletion is blocked."""
        self.object = self.get_object()
        try:
            return super().post(request, *args, **kwargs)
        except ProtectedError:
            messages.error(
                request,
                'Este cadastro está vinculado a outros registros e não pode '
                'ser excluído.',
            )
            return HttpResponseRedirect(self.get_success_url())

    def form_valid(self, form):
        """Show confirmation after the protected deletion succeeds."""
        response = super().form_valid(form)
        messages.success(self.request, 'Cadastro excluído com sucesso.')
        return response


class CompanyDeleteView(
    LoginRequiredMixin,
    OwnerRequiredMixin,
    TenantQuerysetMixin,
    ProtectedDeleteMixin,
    DeleteView,
):
    """Delete an insurer unless related records prevent removal."""

    model = InsuranceCompany
    template_name = 'insurers/company_confirm_delete.html'
    success_url = reverse_lazy('insurers:company_list')


class BranchListView(LoginRequiredMixin, TenantQuerysetMixin, ListView):
    """Search and filter insurance branches visible to the signed-in user."""

    model = Branch
    template_name = 'insurers/branch_list.html'
    context_object_name = 'branches'
    paginate_by = 25

    def get_queryset(self):
        """Apply the search and active-state filters to visible branches."""
        queryset = super().get_queryset()
        query = self.request.GET.get('q', '').strip()
        status = self.request.GET.get('status', '')
        if query:
            queryset = queryset.filter(
                Q(name__icontains=query) | Q(description__icontains=query)
            )
        if status in ('active', 'inactive'):
            queryset = queryset.filter(is_active=(status == 'active'))
        return queryset

    def get_context_data(self, **kwargs):
        """Provide search state and management links to the branch template."""
        context = super().get_context_data(**kwargs)
        context['query'] = self.request.GET.get('q', '').strip()
        context['status'] = self.request.GET.get('status', '')
        context['can_manage'] = bool(self.request.user.brokerage_id) and (
            self.request.user.is_superuser or self.request.user.role == 'owner'
        )
        context['branch_create_url'] = reverse('branches:create')
        return context


class BranchFormMixin:
    """Apply brokerage ownership and success feedback to branch forms."""

    form_class = BranchForm
    template_name = 'insurers/branch_form.html'

    def get_form(self, form_class=None):
        """Bind the current brokerage to the branch form instance."""
        form = super().get_form(form_class)
        if self.request.user.brokerage_id:
            form.instance.brokerage = self.request.user.brokerage
        return form

    def form_valid(self, form):
        """Save the branch under the user's brokerage and show confirmation."""
        if self.request.user.brokerage_id:
            form.instance.brokerage = self.request.user.brokerage
        response = super().form_valid(form)
        messages.success(self.request, 'Ramo salvo com sucesso.')
        return response

    def get_success_url(self):
        """Return the branch list after a successful create or update."""
        return reverse('branches:list')


class BranchCreateView(
    LoginRequiredMixin, OwnerRequiredMixin, BranchFormMixin, CreateView
):
    """Create a new insurance branch for the owner's brokerage."""

    model = Branch


class BranchUpdateView(
    LoginRequiredMixin,
    OwnerRequiredMixin,
    TenantQuerysetMixin,
    BranchFormMixin,
    UpdateView,
):
    """Update an insurance branch visible to the current brokerage owner."""

    model = Branch


class BranchDeleteView(
    LoginRequiredMixin,
    OwnerRequiredMixin,
    TenantQuerysetMixin,
    ProtectedDeleteMixin,
    DeleteView,
):
    """Delete an insurance branch unless related records prevent removal."""

    model = Branch
    template_name = 'insurers/branch_confirm_delete.html'
    success_url = reverse_lazy('branches:list')


class ToggleActiveView(LoginRequiredMixin, OwnerRequiredMixin, View):
    """Toggle a tenant record's active state through an owner-only POST."""

    model = None
    success_route = None
    label = 'Cadastro'

    def post(self, request, *args, **kwargs):
        """Toggle a visible record and redirect to its list."""
        instance = get_object_or_404(
            self.model.objects.for_user(request.user), pk=kwargs['pk']
        )
        instance.is_active = not instance.is_active
        instance.save(update_fields=('is_active', 'updated_at'))
        state = 'ativada' if instance.is_active else 'inativada'
        messages.success(request, f'{self.label} {state} com sucesso.')
        return redirect(self.success_route)


class CompanyToggleView(ToggleActiveView):
    """Activate or deactivate an insurer using the shared toggle workflow."""

    model = InsuranceCompany
    success_route = 'insurers:company_list'
    label = 'Seguradora'


class BranchToggleView(ToggleActiveView):
    """Activate or deactivate a branch using the shared toggle workflow."""

    model = Branch
    success_route = 'branches:list'
    label = 'Ramo'
