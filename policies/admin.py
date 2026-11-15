"""Admin configuration for policies and proposal lifecycle consistency."""

from django.contrib import admin
from django.utils import timezone

from base.admin import TenantModelAdmin
from proposals.models import Proposal

from .models import Policy


@admin.register(Policy)
class PolicyAdmin(TenantModelAdmin):
    """Configure policy search while preserving creator visibility rules."""

    list_display = (
        'number', 'client', 'insurance_company', 'branch', 'status', 'premium',
        'agent', 'producer', 'start_date', 'end_date',
    )
    list_filter = (*TenantModelAdmin.list_filter, 'status', 'branch', 'insurance_company')
    search_fields = ('number', 'client__name', 'insurance_company__name', 'agent__name', 'producer__name')
    list_select_related = ('proposal', 'client', 'insurance_company', 'branch', 'agent', 'producer', 'created_by')
    readonly_fields = ('created_by', 'commission_amount', 'ai_summary', 'created_at', 'updated_at')
    list_per_page = 50

    def get_queryset(self, request):
        """Limit non-owner staff to policies they created."""
        queryset = super().get_queryset(request)
        if not request.user.is_superuser:
            return Policy.objects.for_user(request.user)
        return queryset

    def save_model(self, request, obj, form, change):
        """Assign the creating user when a new policy is added in admin."""
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)

    def delete_model(self, request, obj):
        """Restore the source proposal to approved after policy removal."""
        proposal = obj.proposal if obj.proposal_id else None
        super().delete_model(request, obj)
        if proposal:
            proposal.status = Proposal.Status.APPROVED
            proposal.save(update_fields=('status', 'updated_at'))

    def delete_queryset(self, request, queryset):
        """Restore all linked proposals after a bulk policy deletion."""
        proposal_ids = list(
            queryset.exclude(proposal__isnull=True).values_list('proposal_id', flat=True)
        )
        super().delete_queryset(request, queryset)
        Proposal.objects.filter(pk__in=proposal_ids).update(
            status=Proposal.Status.APPROVED, updated_at=timezone.now()
        )
