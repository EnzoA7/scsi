"""Public health and landing endpoints plus authenticated workspace views."""

from django.contrib.auth.decorators import login_not_required, login_required
from django.http import JsonResponse
from django.utils.decorators import method_decorator
from django.views import View
from django.views.generic import TemplateView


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


class DashboardView(TemplateView):
    """Initial authenticated workspace; domain dashboards arrive in later sprints."""

    template_name = 'base/dashboard.html'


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
