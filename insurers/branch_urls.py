"""URL routes for insurance branch management."""

from django.urls import path

from . import views

app_name = 'branches'

urlpatterns = [
    path('', views.BranchListView.as_view(), name='list'),
    path('new/', views.BranchCreateView.as_view(), name='create'),
    path('<int:pk>/edit/', views.BranchUpdateView.as_view(), name='update'),
    path('<int:pk>/delete/', views.BranchDeleteView.as_view(), name='delete'),
    path('<int:pk>/toggle/', views.BranchToggleView.as_view(), name='toggle'),
]
