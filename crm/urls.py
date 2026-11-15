"""Routes for CRM pipelines, deals, board, and conversion workflows."""

from django.urls import path

from . import views

app_name = 'crm'

urlpatterns = [
    path('', views.KanbanView.as_view(), name='kanban'),
    path('grid/', views.DealListView.as_view(), name='grid'),
    path('pipelines/', views.PipelineListView.as_view(), name='pipelines'),
    path('pipelines/new/', views.PipelineCreateView.as_view(), name='pipeline_create'),
    path('pipelines/<int:pk>/edit/', views.PipelineUpdateView.as_view(), name='pipeline_update'),
    path('pipelines/<int:pk>/delete/', views.PipelineDeleteView.as_view(), name='pipeline_delete'),
    path('pipelines/<int:pk>/default/', views.PipelineSetDefaultView.as_view(), name='pipeline_default'),
    path('pipelines/<int:pipeline_pk>/stages/new/', views.PipelineStageCreateView.as_view(), name='stage_create'),
    path('stages/<int:pk>/edit/', views.PipelineStageUpdateView.as_view(), name='stage_update'),
    path('stages/<int:pk>/delete/', views.PipelineStageDeleteView.as_view(), name='stage_delete'),
    path('deals/new/', views.DealCreateView.as_view(), name='deal_create'),
    path('deals/<int:pk>/', views.DealDetailView.as_view(), name='deal_detail'),
    path('deals/<int:pk>/edit/', views.DealUpdateView.as_view(), name='deal_update'),
    path('deals/<int:pk>/delete/', views.DealDeleteView.as_view(), name='deal_delete'),
    path('deals/<int:pk>/convert-to-proposal/', views.DealConvertToProposalView.as_view(), name='deal_convert'),
    path('api/deals/<int:pk>/move/', views.DealMoveView.as_view(), name='deal_move'),
]
