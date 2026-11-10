"""URL routes for endorsement search and CRUD actions."""

from django.urls import path

from . import views

app_name = 'endorsements'

urlpatterns = [
    path('', views.EndorsementListView.as_view(), name='list'),
    path('new/', views.EndorsementCreateView.as_view(), name='create'),
    path('<int:pk>/', views.EndorsementDetailView.as_view(), name='detail'),
    path('<int:pk>/edit/', views.EndorsementUpdateView.as_view(), name='update'),
    path('<int:pk>/delete/', views.EndorsementDeleteView.as_view(), name='delete'),
]
