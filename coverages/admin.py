"""Admin views for covered items and their coverage records."""

from django.contrib import admin
from django.db import models

from base.admin import TenantModelAdmin

from .models import Coverage, CoveredItem


@admin.register(CoveredItem)
class CoveredItemAdmin(TenantModelAdmin):
    """Show covered items only within the user's tenant and ownership scope."""

    list_display = ('title', 'item_type', 'proposal', 'policy', 'insured_value')
    list_filter = (*TenantModelAdmin.list_filter, 'item_type')
    search_fields = ('title', 'description')
    list_select_related = ('proposal', 'policy')
    list_per_page = 50

    def get_queryset(self, request):
        """Restrict non-owner users to items attached to their own records."""
        queryset = super().get_queryset(request)
        if not request.user.is_superuser and request.user.role != 'owner':
            queryset = queryset.filter(
                models.Q(proposal__created_by=request.user)
                | models.Q(policy__created_by=request.user)
            )
        return queryset


@admin.register(Coverage)
class CoverageAdmin(TenantModelAdmin):
    """Show coverage records within the user's tenant and ownership scope."""

    list_display = ('name', 'covered_item', 'insured_amount', 'updated_at')
    search_fields = ('name', 'covered_item__title')
    list_select_related = ('covered_item',)
    list_per_page = 50

    def get_queryset(self, request):
        """Restrict non-owner users to coverages on their own records."""
        queryset = super().get_queryset(request)
        if not request.user.is_superuser and request.user.role != 'owner':
            queryset = queryset.filter(
                models.Q(covered_item__proposal__created_by=request.user)
                | models.Q(covered_item__policy__created_by=request.user)
            )
        return queryset
