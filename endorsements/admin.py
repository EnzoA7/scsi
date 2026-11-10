"""Admin configuration for tenant-isolated policy endorsements."""

from django.contrib import admin

from base.admin import TenantModelAdmin

from .models import Endorsement


@admin.register(Endorsement)
class EndorsementAdmin(TenantModelAdmin):
    """Configure endorsement administration with policy-based visibility."""

    list_display = ('number', 'policy', 'kind', 'effective_date', 'premium_delta')
    list_filter = (*TenantModelAdmin.list_filter, 'effective_date')
    search_fields = ('number', 'kind', 'policy__number', 'policy__client__name')
    list_select_related = ('policy', 'created_by')
    readonly_fields = ('number', 'created_by', 'created_at', 'updated_at')
    list_per_page = 50

    def get_queryset(self, request):
        """Limit non-owner staff to endorsements on policies they created."""
        queryset = super().get_queryset(request)
        if not request.user.is_superuser and request.user.role != 'owner':
            queryset = queryset.filter(policy__created_by=request.user)
        return queryset

    def save_model(self, request, obj, form, change):
        """Assign the creating user when an endorsement is added in admin."""
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)
