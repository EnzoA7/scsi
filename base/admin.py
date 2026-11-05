"""Admin filters and query restrictions for tenant-owned records."""

from django.contrib import admin

from accounts.models import Brokerage


class TenantBrokerageFilter(admin.SimpleListFilter):
    """Limit brokerage filter choices to the current tenant when needed."""

    title = 'corretora'
    parameter_name = 'brokerage'

    def lookups(self, request, model_admin):
        """Return all brokerage choices only to platform superusers."""
        brokerages = Brokerage.objects.all()
        if not request.user.is_superuser:
            brokerages = brokerages.filter(pk=request.user.brokerage_id)
        return [(brokerage.pk, str(brokerage)) for brokerage in brokerages]

    def queryset(self, request, queryset):
        """Apply the selected brokerage or force the user's own brokerage."""
        if request.user.is_superuser:
            if self.value():
                return queryset.filter(brokerage_id=self.value())
            return queryset
        return queryset.filter(brokerage_id=request.user.brokerage_id)


class TenantModelAdmin(admin.ModelAdmin):
    """Keep tenant records isolated in the Django admin as well as in views."""

    list_filter = (TenantBrokerageFilter,)

    def get_queryset(self, request):
        """Restrict admin records to the signed-in user's brokerage."""
        queryset = super().get_queryset(request)
        if request.user.is_superuser:
            return queryset
        brokerage_id = getattr(request.user, 'brokerage_id', None)
        if brokerage_id is None:
            return queryset.none()
        return queryset.filter(brokerage_id=brokerage_id)

    def get_exclude(self, request, obj=None):
        """Hide brokerage selection from non-superusers."""
        exclude = list(super().get_exclude(request, obj) or ())
        if not request.user.is_superuser and 'brokerage' not in exclude:
            exclude.append('brokerage')
        return exclude

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        """Restrict related-object choices to records visible to this user."""
        if not request.user.is_superuser:
            if db_field.name == 'brokerage':
                kwargs['queryset'] = Brokerage.objects.filter(
                    pk=request.user.brokerage_id
                )
            else:
                related_model = db_field.remote_field.model
                manager = getattr(related_model, 'objects', None)
                if callable(getattr(manager, 'for_user', None)):
                    kwargs['queryset'] = manager.for_user(request.user)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def save_model(self, request, obj, form, change):
        """Prevent non-superusers from assigning records to another tenant."""
        if not request.user.is_superuser:
            obj.brokerage = request.user.brokerage
        super().save_model(request, obj, form, change)
