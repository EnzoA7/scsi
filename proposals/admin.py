"""Admin configuration for proposal records and creator visibility."""

from django.contrib import admin

from base.admin import TenantModelAdmin

from .models import Proposal


@admin.register(Proposal)
class ProposalAdmin(TenantModelAdmin):
    """Configure proposal search and creator-based access in admin."""

    list_display = (
        'number', 'client', 'insurance_company', 'branch', 'status',
        'base_premium', 'updated_at',
    )
    list_filter = (*TenantModelAdmin.list_filter, 'status', 'branch', 'insurance_company')
    search_fields = ('number', 'client__name', 'insurance_company__name')
    list_select_related = ('client', 'insurance_company', 'branch', 'created_by')
    readonly_fields = ('created_by', 'ai_summary', 'created_at', 'updated_at')
    list_per_page = 50

    def get_queryset(self, request):
        """Limit non-owner staff to proposals they created."""
        queryset = super().get_queryset(request)
        if not request.user.is_superuser and request.user.role != 'owner':
            queryset = queryset.filter(created_by=request.user)
        return queryset

    def save_model(self, request, obj, form, change):
        """Assign the creator when a new proposal is added in admin."""
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)
