"""URL routes for claim search and lifecycle actions."""

from django.urls import path

from . import views

app_name = 'claims'

urlpatterns = [
    path('', views.ClaimListView.as_view(), name='list'),
    path('new/', views.ClaimCreateView.as_view(), name='create'),
    path('<int:pk>/', views.ClaimDetailView.as_view(), name='detail'),
    path('<int:pk>/edit/', views.ClaimUpdateView.as_view(), name='update'),
    path('<int:pk>/delete/', views.ClaimDeleteView.as_view(), name='delete'),
]
