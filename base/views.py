from django.http import JsonResponse
from django.views import View


class HealthView(View):
    """Health check público e leve, sem acesso ao banco de dados."""

    def get(self, request):
        return JsonResponse({'status': 'ok'})
