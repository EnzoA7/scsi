"""Admin configuration for tenant-isolated policy renewals."""

from django.contrib import admin

from base.admin import TenantModelAdmin

from .models import Renewal


@admin.register(Renewal)
class RenewalAdmin(TenantModelAdmin):
    """Configure renewal administration with policy-based visibility."""

    list_display = (
        'policy', 'renewal_date', 'new_end_date', 'new_premium', 'status',
        'generated_policy',
    )
    list_filter = (*TenantModelAdmin.list_filter, 'status', 'renewal_date')
    search_fields = ('policy__number', 'policy__client__name', 'generated_policy__number')
    list_select_related = ('policy', 'generated_policy', 'created_by')
    readonly_fields = ('created_by', 'created_at', 'updated_at')
    list_per_page = 50

    def get_queryset(self, request):
        """Limit non-owner staff to renewals on policies they created."""
        queryset = super().get_queryset(request)
        if not request.user.is_superuser and request.user.role != 'owner':
            queryset = queryset.filter(policy__created_by=request.user)
        return queryset

    def save_model(self, request, obj, form, change):
        """Assign the creating user when a renewal is added in admin."""
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)
