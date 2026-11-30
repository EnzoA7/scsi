"""Template context helpers for authenticated workspace pages."""

from .models import Notification


def notification_context(request):
    """Provide the signed-in user's latest notifications and unread count."""
    user = getattr(request, 'user', None)
    if not getattr(user, 'is_authenticated', False):
        return {}
    if request.path.startswith('/admin/'):
        return {}

    notifications = Notification.objects.for_user(user)
    latest_notifications = list(notifications[:5])
    return {
        'latest_notifications': latest_notifications,
        'notification_unread_count': notifications.filter(
            read_at__isnull=True
        ).count(),
        'notification_cursor': max(
            (notification.pk for notification in latest_notifications),
            default=0,
        ),
    }
