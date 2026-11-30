"""Authenticated dashboard endpoint with tenant and role-aware metrics."""

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.shortcuts import render
from django.views import View

from reports.filters import ReportFilterForm

from .services import build_dashboard


class DashboardView(LoginRequiredMixin, View):
    """Render brokerage KPIs, charts, and actionable operational insights."""

    template_name = 'dashboard/dashboard.html'

    def get(self, request, *args, **kwargs):
        """Validate optional filters and render only the user's visible data."""
        if not request.user.brokerage_id:
            raise PermissionDenied('O painel exige uma corretora associada.')
        filter_form = ReportFilterForm(
            request.GET or None,
            user=request.user,
            include_status=False,
        )
        filter_form.is_valid()
        filters = filter_form.cleaned_data if filter_form.is_valid() else {}
        return render(request, self.template_name, {
            'dashboard': build_dashboard(request.user, filters),
            'filter_form': filter_form,
            'filter_query': request.GET.urlencode(),
        })
