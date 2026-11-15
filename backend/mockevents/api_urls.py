from django.urls import path

from . import api

urlpatterns = [
    path('', api.event_list_api, name='mock_event_list'),
    path('organizers/', api.organizer_list_api, name='mock_organizer_list'),
    path('test/<int:test_id>/', api.event_upsert_api, name='mock_event_upsert'),
    path('<int:pk>/report/', api.event_report_api, name='mock_event_report'),
    path('<int:pk>/cancel/', api.event_cancel_api, name='mock_event_cancel'),
    path('<int:pk>/expenses/', api.event_expense_api, name='mock_event_expense'),
    path('<int:pk>/share/approve/', api.share_approve_api, name='mock_event_share_approve'),
    path('<int:pk>/settlement/<str:action>/', api.settlement_api, name='mock_event_settlement'),
    path('<int:pk>/sponsorship/received/', api.sponsorship_received_api, name='mock_event_sponsorship'),
    path('refunds/<int:refund_id>/paid/', api.refund_paid_api, name='mock_event_refund_paid'),
    path('organizer/events/', api.organizer_events_api, name='organizer_events'),
    path('organizer/events/<int:pk>/report/', api.organizer_event_report_api, name='organizer_event_report'),
]
