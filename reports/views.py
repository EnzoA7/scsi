"""Authenticated report screens and filtered CSV/PDF downloads."""

from datetime import date

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import render
from django.urls import reverse
from django.views import View

from .exports import csv_response, pdf_response
from .filters import REPORT_STATUS_CHOICES, ReportFilterForm
from .services import REPORTS, get_filter_labels, get_report_data


def _request_filters(request, report):
    """Validate the shared filters against the current user's tenant."""
    form = ReportFilterForm(
        request.GET or None,
        user=request.user,
        report=report,
    )
    form.is_valid()
    return form, getattr(form, 'cleaned_data', {})


def _ensure_brokerage(user):
    """Prevent platform-wide aggregation from a user without a tenant."""
    if not user.brokerage_id:
        raise PermissionDenied('Relatórios exigem uma corretora associada.')


def _selected_report(request):
    """Return the requested report slug or the default portfolio report."""
    slug = request.GET.get('report', 'clients')
    if slug not in REPORTS:
        raise Http404('Relatório não encontrado.')
    return slug


def _build_reports(request, selected):
    """Build report tables using validated filters and role-aware selectors."""
    form, filters = _request_filters(request, selected)
    reports = [get_report_data(selected, request.user, filters)]
    filter_labels = get_filter_labels(filters, form)
    return reports, form, filters, filter_labels


class ReportListView(LoginRequiredMixin, View):
    """Render a filterable report with a compact, paginated results table."""

    template_name = 'reports/report_list.html'
    paginate_by = 50

    def get(self, request, *args, **kwargs):
        """Validate filters and display the selected tenant-scoped report."""
        _ensure_brokerage(request.user)
        slug = _selected_report(request)
        report_data, form, filters, filter_labels = _build_reports(request, slug)
        report = report_data[0]
        page = Paginator(report['rows'], self.paginate_by).get_page(
            request.GET.get('page')
        )
        report['rows'] = page.object_list
        params = request.GET.copy()
        params.pop('page', None)
        params.pop('format', None)
        params.pop('report', None)
        report_links = []
        for report_key, report_title in REPORTS.items():
            link_params = request.GET.copy()
            link_params.pop('page', None)
            link_params.pop('format', None)
            link_params.pop('report', None)
            valid_statuses = {
                value for value, _ in REPORT_STATUS_CHOICES.get(report_key, ())
            }
            if link_params.get('status') not in valid_statuses:
                link_params.pop('status', None)
            link_params['report'] = report_key
            report_links.append({
                'slug': report_key,
                'title': report_title,
                'url': f'{reverse("reports:list")}?{link_params.urlencode()}',
            })
        return render(request, self.template_name, {
            'report': report,
            'report_slug': slug,
            'report_links': report_links,
            'filter_form': form,
            'filter_labels': filter_labels,
            'page_obj': page,
            'filter_query': params.urlencode(),
            'export_csv_url': self._export_url(request, slug, 'csv'),
            'export_pdf_url': self._export_url(request, slug, 'pdf'),
            'export_all_pdf_url': self._export_url(request, 'all', 'pdf'),
        })

    @staticmethod
    def _export_url(request, slug, file_format):
        """Keep active filters when creating an export link."""
        params = request.GET.copy()
        params.pop('page', None)
        params['report'] = slug
        params['format'] = file_format
        return f'{reverse("reports:export")}?{params.urlencode()}'


class ReportExportView(LoginRequiredMixin, View):
    """Stream a filtered CSV or branded PDF without exposing hidden records."""

    def get(self, request, *args, **kwargs):
        """Build the requested report export for the signed-in brokerage."""
        _ensure_brokerage(request.user)
        file_format = request.GET.get('format')
        if file_format not in ('csv', 'pdf'):
            raise Http404('Formato de exportação não suportado.')
        selected = request.GET.get('report', 'clients')
        if selected == 'all':
            if file_format != 'pdf':
                raise Http404('A exportação consolidada está disponível em PDF.')
            slugs = list(REPORTS)
        elif selected in REPORTS:
            slugs = [selected]
        else:
            raise Http404('Relatório não encontrado.')

        reports = []
        filter_labels = []
        for slug in slugs:
            filter_slug = 'all' if selected == 'all' else slug
            form, filters = _request_filters(request, filter_slug)
            reports.append(get_report_data(slug, request.user, filters))
            filter_labels = get_filter_labels(filters, form)

        filename = f'relatorio-{selected}-{date.today():%Y%m%d}'
        if file_format == 'csv':
            return csv_response(reports, filename)
        return pdf_response(reports, filter_labels, filename)
