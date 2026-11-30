"""Public health and landing endpoints plus authenticated workspace views."""

from django.contrib.auth.decorators import login_not_required, login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views import View
from django.views.generic import ListView, TemplateView

from .models import Notification


@method_decorator(login_not_required, name='dispatch')
class HealthView(View):
    """Provide a lightweight public health check without database access."""

    def get(self, request):
        """Return a lightweight status without querying the database."""
        return JsonResponse({'status': 'ok'})


@method_decorator(login_not_required, name='dispatch')
class LandingView(TemplateView):
    """Public product landing page."""

    template_name = 'accounts/landing.html'


@method_decorator(login_required, name='dispatch')
class ThemePreferenceView(View):
    """Persist the current user's light/dark interface preference."""

    def post(self, request):
        """Validate and persist the user's interface theme preference."""
        theme = request.POST.get('theme')
        if theme not in ('light', 'dark'):
            return JsonResponse(
                {'error': 'Selecione um tema válido.'}, status=400
            )

        request.user.theme_preference = theme
        request.user.save(update_fields=('theme_preference', 'updated_at'))
        return JsonResponse({'theme': theme})


class NotificationListView(LoginRequiredMixin, ListView):
    """Show all notifications for the signed-in user."""

    context_object_name = 'notifications'
    template_name = 'base/notification_list.html'
    paginate_by = 20

    def get_queryset(self):
        """Keep notification history scoped to the current user."""
        return Notification.objects.for_user(self.request.user)


class NotificationStatusView(LoginRequiredMixin, View):
    """Expose a small, user-scoped payload for the notification bell."""

    def get(self, request):
        """Return unread count, recent items, and newly arrived notifications."""
        queryset = Notification.objects.for_user(request.user)
        after = request.GET.get('after', '0')
        try:
            cursor = max(0, int(after))
        except (TypeError, ValueError):
            cursor = 0

        latest = list(queryset[:5])
        new_notifications = list(
            queryset.filter(pk__gt=cursor).order_by('pk')[:10]
        )
        next_cursor = (
            new_notifications[-1].pk if new_notifications else cursor
        )
        return JsonResponse(
            {
                'unread_count': queryset.filter(
                    read_at__isnull=True
                ).count(),
                'cursor': next_cursor,
                'latest': [
                    {
                        'id': notification.pk,
                        'title': notification.title,
                        'message': notification.message,
                        'url': notification.url,
                        'read': notification.read_at is not None,
                        'created_at': notification.created_at.isoformat(),
                        'read_url': reverse(
                            'base:notification_mark_read',
                            args=(notification.pk,),
                        ),
                    }
                    for notification in latest
                ],
                'new': [
                    {
                        'id': notification.pk,
                        'title': notification.title,
                        'message': notification.message,
                    }
                    for notification in new_notifications
                ],
            },
            headers={'Cache-Control': 'no-store'},
        )


class NotificationMarkReadView(LoginRequiredMixin, View):
    """Mark one of the current user's notifications as read."""

    def post(self, request, pk):
        """Mark the selected notification read without exposing other users' rows."""
        notification = get_object_or_404(
            Notification.objects.for_user(request.user),
            pk=pk,
        )
        if notification.read_at is None:
            notification.read_at = timezone.now()
            notification.save(update_fields=('read_at', 'updated_at'))

        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse(
                {
                    'success': True,
                    'id': notification.pk,
                    'unread_count': Notification.objects.for_user(
                        request.user
                    ).filter(read_at__isnull=True).count(),
                }
            )
        return redirect('base:notifications')


class NotificationMarkAllReadView(LoginRequiredMixin, View):
    """Mark all of the current user's unread notifications as read."""

    def post(self, request):
        """Mark this user's unread notifications read in one database update."""
        read_at = timezone.now()
        updated = Notification.objects.for_user(request.user).filter(
            read_at__isnull=True
        ).update(read_at=read_at, updated_at=read_at)

        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse(
                {
                    'success': True,
                    'updated': updated,
                    'unread_count': 0,
                }
            )
        return redirect('base:notifications')
