"""URL routes for AI summaries and streaming conversations."""

from django.urls import path

from .views import (
    ChatMessageCreateView,
    ChatSessionCreateView,
    ChatSessionDeleteView,
    ChatSessionDetailView,
    ChatView,
    ChatStreamView,
    EntitySummaryRequestView,
)

app_name = 'ai'

urlpatterns = [
    path('chat/', ChatView.as_view(), name='chat'),
    path('chat/sessions/new/', ChatSessionCreateView.as_view(), name='session_create'),
    path(
        'chat/sessions/<int:pk>/',
        ChatSessionDetailView.as_view(),
        name='session_detail',
    ),
    path(
        'chat/sessions/<int:pk>/delete/',
        ChatSessionDeleteView.as_view(),
        name='session_delete',
    ),
    path(
        'chat/sessions/<int:pk>/messages/',
        ChatMessageCreateView.as_view(),
        name='message_create',
    ),
    path(
        'chat/messages/<int:pk>/stream/',
        ChatStreamView.as_view(),
        name='stream',
    ),
    path(
        'summaries/<str:entity_type>/<int:pk>/',
        EntitySummaryRequestView.as_view(),
        name='summary_request',
    ),
]
