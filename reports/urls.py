"""URL routes for brokerage reports and filtered exports."""

from django.urls import path

from .views import ReportExportView, ReportListView

app_name = 'reports'

urlpatterns = [
    path('', ReportListView.as_view(), name='list'),
    path('export/', ReportExportView.as_view(), name='export'),
]
