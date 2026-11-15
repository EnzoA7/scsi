"""Routes for agent and producer directories and owner management."""

from django.urls import path

from . import views

app_name = 'partners'

urlpatterns = [
    path('agents/', views.AgentListView.as_view(), name='agents'),
    path('agents/new/', views.AgentCreateView.as_view(), name='agent_create'),
    path('agents/<int:pk>/edit/', views.AgentUpdateView.as_view(), name='agent_update'),
    path('agents/<int:pk>/delete/', views.AgentDeleteView.as_view(), name='agent_delete'),
    path('agents/<int:pk>/toggle/', views.AgentToggleView.as_view(), name='agent_toggle'),
    path('producers/', views.ProducerListView.as_view(), name='producers'),
    path('producers/new/', views.ProducerCreateView.as_view(), name='producer_create'),
    path('producers/<int:pk>/edit/', views.ProducerUpdateView.as_view(), name='producer_update'),
    path('producers/<int:pk>/delete/', views.ProducerDeleteView.as_view(), name='producer_delete'),
    path('producers/<int:pk>/toggle/', views.ProducerToggleView.as_view(), name='producer_toggle'),
]
