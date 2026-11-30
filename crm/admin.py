"""Tenant-scoped Django admin for CRM pipelines, stages, and deals."""

from django.contrib import admin

from accounts.models import User
from base.admin import TenantModelAdmin

from .models import Deal, DealStageHistory, Pipeline, PipelineStage
from .permissions import can_manage_deal


class PipelineOwnerAdmin(TenantModelAdmin):
    """Restrict pipeline configuration in admin to brokerage owners."""

    def has_add_permission(self, request):
        """Allow pipeline creation only to brokerage owners."""
        return (
            bool(request.user.brokerage_id)
            and request.user.role == 'owner'
            and super().has_add_permission(request)
        )

    def has_change_permission(self, request, obj=None):
        """Allow pipeline changes only to brokerage owners."""
        return (
            bool(request.user.brokerage_id)
            and request.user.role == 'owner'
            and super().has_change_permission(request, obj)
        )

    def has_delete_permission(self, request, obj=None):
        """Allow pipeline deletion only to brokerage owners."""
        return (
            bool(request.user.brokerage_id)
            and request.user.role == 'owner'
            and super().has_delete_permission(request, obj)
        )


@admin.register(Pipeline)
class PipelineAdmin(PipelineOwnerAdmin):
    """Configure searchable tenant pipeline records in the admin."""

    list_display = ('name', 'is_default', 'updated_at')
    list_filter = (*TenantModelAdmin.list_filter, 'is_default')
    search_fields = ('name',)
    list_per_page = 50


@admin.register(PipelineStage)
class PipelineStageAdmin(PipelineOwnerAdmin):
    """Configure searchable ordered stages in the tenant admin."""

    list_display = ('name', 'pipeline', 'color', 'order', 'is_won', 'is_lost')
    list_filter = (*TenantModelAdmin.list_filter, 'is_won', 'is_lost')
    search_fields = ('name', 'pipeline__name')
    list_select_related = ('pipeline',)
    list_per_page = 50

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        """Limit a stage's pipeline selection to the current brokerage."""
        if db_field.name == 'pipeline' and not request.user.is_superuser:
            kwargs['queryset'] = Pipeline.objects.filter(
                brokerage_id=request.user.brokerage_id
            )
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(Deal)
class DealAdmin(TenantModelAdmin):
    """Search and edit deals within each user's brokerage and role scope."""

    list_display = (
        'title',
        'client',
        'stage',
        'agent',
        'producer',
        'value',
        'expected_close_date',
        'updated_at',
    )
    search_fields = (
        'title',
        'client__name',
        'insurance_company__name',
        'branch__name',
        'agent__name',
        'producer__name',
    )
    list_select_related = (
        'client',
        'stage__pipeline',
        'agent',
        'producer',
        'created_by',
    )
    list_per_page = 50

    def get_queryset(self, request):
        """Apply brokerage isolation and the CRM role visibility matrix."""
        if not request.user.brokerage_id:
            return super().get_queryset(request)
        return Deal.objects.for_user(request.user).select_related(
            'client',
            'stage__pipeline',
            'agent',
            'producer',
            'created_by',
        )

    def has_add_permission(self, request):
        """Allow brokerage staff to create deals from the admin."""
        return (
            bool(request.user.brokerage_id)
            and request.user.is_staff
            and super().has_add_permission(request)
        )

    def has_change_permission(self, request, obj=None):
        """Allow a user to edit only deals they may manage."""
        if obj is not None and not can_manage_deal(request.user, obj):
            return False
        return (
            bool(request.user.brokerage_id)
            and request.user.is_staff
            and super().has_change_permission(request, obj)
        )

    def has_delete_permission(self, request, obj=None):
        """Allow a user to delete only deals they may manage."""
        if obj is not None and not can_manage_deal(request.user, obj):
            return False
        return (
            bool(request.user.brokerage_id)
            and request.user.is_staff
            and super().has_delete_permission(request, obj)
        )

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        """Keep admin relation choices inside the user's brokerage."""
        if not request.user.is_superuser and request.user.brokerage_id:
            if db_field.name == 'created_by':
                kwargs['queryset'] = User.objects.filter(
                    brokerage_id=request.user.brokerage_id
                )
            elif db_field.name == 'stage':
                kwargs['queryset'] = PipelineStage.objects.filter(
                    brokerage_id=request.user.brokerage_id
                ).select_related('pipeline')
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def save_model(self, request, obj, form, change):
        """Bind admin-created deals to the signed-in user and brokerage."""
        if not request.user.is_superuser:
            obj.brokerage = request.user.brokerage
            if not change:
                obj.created_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(DealStageHistory)
class DealStageHistoryAdmin(TenantModelAdmin):
    """Inspect role-visible stage transitions without editing the audit trail."""

    list_display = ('deal', 'from_stage', 'to_stage', 'moved_at')
    list_filter = (*TenantModelAdmin.list_filter, 'moved_at')
    search_fields = ('deal__title', 'from_stage__name', 'to_stage__name')
    list_select_related = ('deal', 'from_stage', 'to_stage')
    readonly_fields = (
        'brokerage',
        'deal',
        'from_stage',
        'to_stage',
        'moved_at',
        'created_at',
        'updated_at',
    )
    list_per_page = 50

    def get_queryset(self, request):
        """Limit audit rows to deals visible to the current role."""
        queryset = super().get_queryset(request)
        if not request.user.brokerage_id:
            return queryset
        return DealStageHistory.objects.for_user(
            request.user
        ).select_related('deal', 'from_stage', 'to_stage')

    def has_add_permission(self, request):
        """Keep stage audit rows restricted to CRM-created transitions."""
        return False

    def has_view_permission(self, request, obj=None):
        """Allow tenant staff to inspect the immutable, role-scoped audit trail."""
        return request.user.is_superuser or bool(
            request.user.is_staff and request.user.brokerage_id
        )

    def has_change_permission(self, request, obj=None):
        """Prevent manual edits to recorded stage transitions."""
        return False

    def has_delete_permission(self, request, obj=None):
        """Prevent deletion of the CRM stage audit trail."""
        return False
