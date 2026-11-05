"""URL routes for insurer listing and record management."""

from django.urls import path

from . import views

app_name = 'insurers'

urlpatterns = [
    path('', views.CompanyListView.as_view(), name='company_list'),
    path('new/', views.CompanyCreateView.as_view(), name='company_create'),
    path('<int:pk>/edit/', views.CompanyUpdateView.as_view(), name='company_update'),
    path('<int:pk>/delete/', views.CompanyDeleteView.as_view(), name='company_delete'),
    path('<int:pk>/toggle/', views.CompanyToggleView.as_view(), name='company_toggle'),
]
