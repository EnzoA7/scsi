"""Tenant-scoped Django admin configuration for commissions and payouts."""

from django.contrib import admin

from base.admin import TenantModelAdmin

from .models import Commission, CommissionSplit


@admin.register(Commission)
class CommissionAdmin(TenantModelAdmin):
    """Configure searchable incoming brokerage commissions."""

    list_display = ('policy', 'base_amount', 'total_amount', 'status', 'paid_at')
    list_filter = (*TenantModelAdmin.list_filter, 'status')
    search_fields = ('policy__number', 'policy__client__name')
    list_select_related = ('policy', 'policy__client')
    list_per_page = 50

    def has_view_permission(self, request, obj=None):
        """Keep brokerage-wide commission totals visible to owners only."""
        return (
            request.user.is_superuser or request.user.role == 'owner'
        ) and super().has_view_permission(request, obj)

    def has_change_permission(self, request, obj=None):
        """Allow only owners to update incoming commission records."""
        return (
            request.user.is_superuser or request.user.role == 'owner'
        ) and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        """Allow only owners to delete commission records."""
        return (
            request.user.is_superuser or request.user.role == 'owner'
        ) and super().has_delete_permission(request, obj)


@admin.register(CommissionSplit)
class CommissionSplitAdmin(TenantModelAdmin):
    """Configure searchable, tenant-isolated partner payout rows."""

    list_display = (
        'commission', 'party_type', 'agent', 'producer', 'percent', 'amount',
        'status', 'paid_at',
    )
    list_filter = (*TenantModelAdmin.list_filter, 'party_type', 'status')
    search_fields = (
        'commission__policy__number', 'agent__name', 'producer__name'
    )
    list_select_related = (
        'commission', 'commission__policy', 'agent', 'producer'
    )
    list_per_page = 50

    def get_queryset(self, request):
        """Scope payout rows to the tenant and linked partner role."""
        return CommissionSplit.objects.for_user(request.user)

    def has_change_permission(self, request, obj=None):
        """Keep payout amounts and payment states owner-managed."""
        return (
            request.user.is_superuser or request.user.role == 'owner'
        ) and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        """Allow payout deletion only to owners and platform superusers."""
        return (
            request.user.is_superuser or request.user.role == 'owner'
        ) and super().has_delete_permission(request, obj)
