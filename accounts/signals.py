"""Create and synchronize Django permission groups for account roles."""

from django.contrib.auth.models import Group, Permission
from django.db.models.signals import post_migrate
from django.dispatch import receiver


ROLE_PERMISSIONS = {
    'owner': (
        'manage_brokerage_users',
        'view_brokerage_records',
        'view_team_records',
        'view_assigned_records',
    ),
    'agent': ('view_team_records', 'view_assigned_records'),
    'producer': ('view_assigned_records',),
}


@receiver(post_migrate, dispatch_uid='accounts.create_role_groups')
def create_role_groups(sender, **kwargs):
    """Assign configured permissions to each account role after migration."""
    if sender.label != 'accounts':
        return

    permissions = Permission.objects.filter(
        content_type__app_label='accounts',
        codename__in={
            permission
            for role_permissions in ROLE_PERMISSIONS.values()
            for permission in role_permissions
        },
    )
    permissions_by_codename = {
        permission.codename: permission for permission in permissions
    }

    for role, permission_codenames in ROLE_PERMISSIONS.items():
        group, _ = Group.objects.get_or_create(name=role)
        role_permissions = [
            permissions_by_codename[codename]
            for codename in permission_codenames
            if codename in permissions_by_codename
        ]
        group.permissions.set(role_permissions)
