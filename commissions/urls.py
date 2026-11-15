"""Routes for commission statements and owner payment actions."""

from django.urls import path

from . import views

app_name = 'commissions'

urlpatterns = [
    path('', views.CommissionListView.as_view(), name='list'),
    path('<int:pk>/toggle-payment/', views.ToggleCommissionPaymentView.as_view(), name='toggle_payment'),
    path('splits/<int:pk>/toggle-payment/', views.ToggleSplitPaymentView.as_view(), name='toggle_split_payment'),
]
