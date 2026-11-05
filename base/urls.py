"""URL routes for the landing page, dashboard, and user preferences."""

from django.urls import path

from .views import DashboardView, LandingView, ThemePreferenceView

app_name = 'base'

urlpatterns = [
    path('', LandingView.as_view(), name='landing'),
    path('dashboard/', DashboardView.as_view(), name='dashboard'),
    path(
        'preferences/theme/',
        ThemePreferenceView.as_view(),
        name='theme_preference',
    ),
]
