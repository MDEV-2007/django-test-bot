from django.urls import path

from . import api

urlpatterns = [
    path('resolve/<str:code>/', api.resolve_api, name='partner_resolve'),
    path('me/', api.my_program_api, name='partner_me'),
    path('admin/programs/', api.admin_programs_api, name='partner_admin_programs'),
    path('admin/programs/<int:pk>/<str:action>/', api.admin_program_action_api, name='partner_admin_program_action'),
    path('admin/commissions/', api.admin_commissions_api, name='partner_admin_commissions'),
    path('admin/commissions/<int:pk>/<str:action>/', api.admin_commission_action_api, name='partner_admin_commission_action'),
]
