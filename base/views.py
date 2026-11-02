from django.contrib.auth.decorators import login_not_required
from django.http import JsonResponse
from django.utils.decorators import method_decorator
from django.views import View
from django.views.generic import TemplateView


@method_decorator(login_not_required, name='dispatch')
class HealthView(View):
    """Health check público e leve, sem acesso ao banco de dados."""

    def get(self, request):
        return JsonResponse({'status': 'ok'})


@method_decorator(login_not_required, name='dispatch')
class LandingView(TemplateView):
    """Public product landing page."""

    template_name = 'accounts/landing.html'
