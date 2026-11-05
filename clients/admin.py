"""Admin configuration for tenant-isolated client records."""

from django.contrib import admin

from base.admin import TenantModelAdmin

from .models import Client


@admin.register(Client)
class ClientAdmin(TenantModelAdmin):
    """Expose client records while restricting staff to their own records."""

    list_display = ('name', 'client_type', 'document', 'email', 'phone', 'created_by')
    list_filter = (*TenantModelAdmin.list_filter, 'client_type')
    search_fields = ('name', 'document', 'email', 'phone')
    readonly_fields = ('created_by', 'ai_summary', 'created_at', 'updated_at')
    list_per_page = 50

    def get_queryset(self, request):
        """Limit non-owner staff to clients they created."""
        queryset = super().get_queryset(request)
        if not request.user.is_superuser and request.user.role != 'owner':
            return queryset.filter(created_by=request.user)
        return queryset

    def save_model(self, request, obj, form, change):
        """Record the creator when a new client is added through admin."""
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)
