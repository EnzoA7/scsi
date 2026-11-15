"""Tenant-scoped Django admin configuration for partner records."""

from django.contrib import admin
from django.db.models import Q

from accounts.models import User
from base.admin import TenantModelAdmin

from .models import Agent, Producer


class PartnerAdmin(TenantModelAdmin):
    """Restrict linked accounts and partner relationships to the tenant."""

    def get_queryset(self, request):
        """Limit partners in admin to records visible to the user's role."""
        return self.model.objects.for_user(request.user)

    def has_add_permission(self, request):
        """Allow partner creation only to owners and platform superusers."""
        return (
            request.user.is_superuser or request.user.role == 'owner'
        ) and super().has_add_permission(request)

    def has_change_permission(self, request, obj=None):
        """Allow partner edits only to owners and platform superusers."""
        return (
            request.user.is_superuser or request.user.role == 'owner'
        ) and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        """Allow partner deletion only to owners and platform superusers."""
        return (
            request.user.is_superuser or request.user.role == 'owner'
        ) and super().has_delete_permission(request, obj)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        """Limit linked accounts to the matching role and brokerage."""
        if db_field.name == 'user':
            reverse_name = (
                'partner_agent__isnull'
                if self.model is Agent
                else 'partner_producer__isnull'
            )
            role = User.Role.AGENT if self.model is Agent else User.Role.PRODUCER
            queryset = User.objects.filter(role=role)
            if not request.user.is_superuser:
                queryset = queryset.filter(brokerage_id=request.user.brokerage_id)
            current_id = getattr(request.resolver_match, 'kwargs', {}).get('object_id')
            if current_id:
                current = self.get_queryset(request).filter(pk=current_id).first()
                if current and current.user_id:
                    queryset = queryset.filter(
                        Q(**{reverse_name: True}) | Q(pk=current.user_id)
                    )
                else:
                    queryset = queryset.filter(**{reverse_name: True})
            else:
                queryset = queryset.filter(**{reverse_name: True})
            kwargs['queryset'] = queryset.order_by('full_name', 'email')
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(Agent)
class AgentAdmin(PartnerAdmin):
    """Configure searchable agent records in the tenant-aware admin."""

    list_display = ('name', 'is_company', 'document', 'commission_percent', 'is_active')
    list_filter = (*TenantModelAdmin.list_filter, 'is_company', 'is_active')
    search_fields = ('name', 'document', 'email', 'phone')
    list_select_related = ('user',)
    list_per_page = 50


@admin.register(Producer)
class ProducerAdmin(PartnerAdmin):
    """Configure searchable producer records in the tenant-aware admin."""

    list_display = ('name', 'agent', 'document', 'commission_percent', 'is_active')
    list_filter = (*TenantModelAdmin.list_filter, 'is_active')
    search_fields = ('name', 'document', 'email', 'agent__name')
    list_select_related = ('agent', 'user')
    list_per_page = 50
