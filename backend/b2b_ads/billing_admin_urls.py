from django.urls import path

from . import billing_admin_api as api

urlpatterns = [
    path('deposits/', api.deposits_api, name='ads_admin_deposits'),
    path('deposits/<int:pk>/<str:action>/', api.deposit_review_api, name='ads_admin_deposit_review'),
    path('charges/<int:pk>/refund/', api.charge_refund_api, name='ads_admin_charge_refund'),
    path('wallets/<int:center_id>/adjust/', api.wallet_adjust_api, name='ads_admin_wallet_adjust'),
    path('fraud/', api.fraud_api, name='ads_admin_fraud'),
    path('disputes/', api.disputes_api, name='ads_admin_disputes'),
    path('disputes/<int:pk>/<str:action>/', api.dispute_resolve_api, name='ads_admin_dispute_resolve'),
    path('pricing/', api.pricing_api, name='ads_admin_pricing'),
    path('pricing/<int:pk>/deactivate/', api.pricing_deactivate_api, name='ads_admin_pricing_deactivate'),
]
