from django.urls import path

from . import billing_admin_api as api

urlpatterns = [
    path('deposits/', api.deposits_api, name='ads_admin_deposits'),
    path('deposits/<int:pk>/<str:action>/', api.deposit_review_api, name='ads_admin_deposit_review'),
    path('charges/<int:pk>/refund/', api.charge_refund_api, name='ads_admin_charge_refund'),
    path('wallets/<int:center_id>/adjust/', api.wallet_adjust_api, name='ads_admin_wallet_adjust'),
]
