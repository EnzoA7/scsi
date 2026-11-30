"""URL routes for workspace, notifications, preferences, and attachments."""

from django.urls import path

from .attachment_views import AttachmentDownloadView, AttachmentUploadView
from .views import (
    LandingView,
    NotificationListView,
    NotificationMarkAllReadView,
    NotificationMarkReadView,
    NotificationStatusView,
    ThemePreferenceView,
)

app_name = 'base'

urlpatterns = [
    path('', LandingView.as_view(), name='landing'),
    path(
        'preferences/theme/',
        ThemePreferenceView.as_view(),
        name='theme_preference',
    ),
    path(
        'notifications/',
        NotificationListView.as_view(),
        name='notifications',
    ),
    path(
        'notifications/status/',
        NotificationStatusView.as_view(),
        name='notification_status',
    ),
    path(
        'notifications/read-all/',
        NotificationMarkAllReadView.as_view(),
        name='notification_mark_all_read',
    ),
    path(
        'notifications/<int:pk>/read/',
        NotificationMarkReadView.as_view(),
        name='notification_mark_read',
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
