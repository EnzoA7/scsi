"""Admin configuration for tenant-isolated insurance claims."""

from django.contrib import admin

from base.admin import TenantModelAdmin

from .models import Claim


@admin.register(Claim)
class ClaimAdmin(TenantModelAdmin):
    """Configure claim administration with policy-based staff visibility."""

    list_display = (
        'number', 'policy', 'covered_item', 'status', 'occurrence_date',
        'estimated_amount', 'approved_amount',
    )
    list_filter = (*TenantModelAdmin.list_filter, 'status', 'occurrence_date')
    search_fields = ('number', 'policy__number', 'policy__client__name', 'covered_item__title')
    list_select_related = ('policy', 'covered_item', 'created_by')
    readonly_fields = ('number', 'reported_at', 'created_by', 'ai_summary', 'created_at', 'updated_at')
    list_per_page = 50

    def get_queryset(self, request):
        """Limit non-owner staff to claims on policies they created."""
        queryset = super().get_queryset(request)
        if not request.user.is_superuser and request.user.role != 'owner':
            queryset = queryset.filter(policy__created_by=request.user)
        return queryset

    def save_model(self, request, obj, form, change):
        """Assign the creating user when a claim is added in admin."""
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)
