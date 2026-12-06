"""Admin screens restricted to the signed-in user's saved conversations."""

from django.contrib import admin

from .models import ChatMessage, ChatSession


@admin.register(ChatSession)
class ChatSessionAdmin(admin.ModelAdmin):
    """Keep saved sessions private to their owner in the Django admin."""

    list_display = ('title', 'user', 'updated_at')
    search_fields = ('title', 'user__email')
    readonly_fields = ('created_at', 'updated_at')

    def get_queryset(self, request):
        """Limit staff to their own sessions and superusers to all sessions."""
        queryset = super().get_queryset(request)
        if request.user.is_superuser:
            return queryset
        return queryset.filter(user=request.user)

    def has_change_permission(self, request, obj=None):
        """Allow edits only to the owner of the selected chat session."""
        return (
            super().has_change_permission(request, obj)
            and (obj is None or request.user.is_superuser or obj.user_id == request.user.pk)
        )

    def has_delete_permission(self, request, obj=None):
        """Allow deletion only to the owner of the selected chat session."""
        return (
            super().has_delete_permission(request, obj)
            and (obj is None or request.user.is_superuser or obj.user_id == request.user.pk)
        )


@admin.register(ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    """Expose conversation messages without crossing user boundaries."""

    list_display = ('session', 'role', 'created_at')
    list_filter = ('role',)
    search_fields = ('content', 'session__title', 'session__user__email')
    readonly_fields = ('session', 'role', 'content', 'created_at', 'updated_at')

    def get_queryset(self, request):
        """Limit messages to the current user's sessions."""
        queryset = super().get_queryset(request)
        if request.user.is_superuser:
            return queryset
        return queryset.filter(session__user=request.user)

    def has_add_permission(self, request):
        """Require chat messages to pass through the validated chat workflow."""
        return False

    def has_change_permission(self, request, obj=None):
        """Keep stored conversation content read-only in the admin."""
        return request.method == 'GET' and super().has_view_permission(
            request, obj
        )

    def has_delete_permission(self, request, obj=None):
        """Allow deletion only to the owner of the parent session."""
        return (
            super().has_delete_permission(request, obj)
            and (
                obj is None
                or request.user.is_superuser
                or obj.session.user_id == request.user.pk
            )
        )
