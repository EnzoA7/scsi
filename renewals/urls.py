"""URL routes for renewal records and policies approaching expiry."""

from django.urls import path

from . import views

app_name = 'renewals'

urlpatterns = [
    path('', views.RenewalListView.as_view(), name='list'),
    path('due/', views.RenewalPoliciesDueView.as_view(), name='due'),
    path('new/', views.RenewalCreateView.as_view(), name='create'),
    path('<int:pk>/', views.RenewalDetailView.as_view(), name='detail'),
    path('<int:pk>/edit/', views.RenewalUpdateView.as_view(), name='update'),
    path('<int:pk>/delete/', views.RenewalDeleteView.as_view(), name='delete'),
]
