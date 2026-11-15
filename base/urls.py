"""URL routes for workspace, preferences, and private attachment actions."""

from django.urls import path

from .attachment_views import AttachmentDownloadView, AttachmentUploadView
from .views import DashboardView, LandingView, ThemePreferenceView

app_name = 'base'

urlpatterns = [
    path('', LandingView.as_view(), name='landing'),
    path('dashboard/', DashboardView.as_view(), name='dashboard'),
    path(
        'preferences/theme/',
        ThemePreferenceView.as_view(),
        name='theme_preference',
    ),
    path(
        'attachments/<str:entity_type>/<int:object_id>/upload/',
        AttachmentUploadView.as_view(),
        name='attachment_upload',
    ),
    path(
        'attachments/<int:pk>/download/',
        AttachmentDownloadView.as_view(),
        name='attachment_download',
    ),
]
