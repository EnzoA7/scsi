from django.urls import path

from .views import LandingView

app_name = 'base'

urlpatterns = [
    path('', LandingView.as_view(), name='landing'),
]
