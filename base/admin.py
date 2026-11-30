"""Admin filters and query restrictions for tenant-owned records."""

from pathlib import Path

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied

from accounts.models import Brokerage

from .models import Attachment, Notification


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


@admin.register(Attachment)
class AttachmentAdmin(TenantModelAdmin):
    """Expose attachment metadata without creating a public file link."""

    list_display = (
        'original_name',
        'file_size',
        'brokerage',
        'uploaded_by',
        'created_at',
    )
    search_fields = ('original_name', 'uploaded_by__email')
    readonly_fields = (
        'brokerage',
        'content_type',
        'object_id',
        'file_label',
        'original_name',
        'file_size',
        'uploaded_by',
        'created_at',
        'updated_at',
    )
    fields = readonly_fields

    @admin.display(description='arquivo armazenado')
    def file_label(self, obj):
        """Show only the private storage basename, never a public URL."""
        return Path(obj.file.name).name if obj and obj.file else '—'

    def has_add_permission(self, request):
        """Require attachment uploads to pass through the validated workflow."""
        return False

    def has_change_permission(self, request, obj=None):
        """Keep attachment metadata read-only in Django admin."""
        return request.method == 'GET' and super().has_view_permission(
            request, obj
        )


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    """Keep notification administration within the staff member's tenant."""

    list_display = ('title', 'user', 'created_at', 'read_at')
    list_filter = ('read_at', 'user__role')
    search_fields = ('title', 'message', 'user__email')
    readonly_fields = ('created_at', 'updated_at')

    def get_queryset(self, request):
        """Restrict non-superuser staff to their brokerage's notifications."""
        queryset = super().get_queryset(request)
        if request.user.is_superuser:
            return queryset
        brokerage_id = getattr(request.user, 'brokerage_id', None)
        if brokerage_id is None:
            return queryset.none()
        return queryset.filter(user__brokerage_id=brokerage_id)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        """Limit notification recipients to users in the current brokerage."""
        if db_field.name == 'user' and not request.user.is_superuser:
            users = get_user_model().objects.none()
            if request.user.brokerage_id is not None:
                users = get_user_model().objects.filter(
                    brokerage_id=request.user.brokerage_id
                )
            kwargs['queryset'] = users
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def save_model(self, request, obj, form, change):
        """Prevent staff from assigning notifications across brokerages."""
        if not request.user.is_superuser and (
            request.user.brokerage_id is None
            or obj.user.brokerage_id != request.user.brokerage_id
        ):
            raise PermissionDenied
        super().save_model(request, obj, form, change)
