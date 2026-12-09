from django.urls import path

from . import api

app_name = 'tutor_api'

urlpatterns = [
    path('status/', api.status_api, name='status'),
    path('chat/stream/', api.ChatStreamAPI.as_view(), name='chat_stream'),
    path('chat/history/', api.history_api, name='history'),
    path('chat/conversations/', api.conversations_api, name='conversations'),
    path('chat/conversations/<int:conversation_id>/', api.conversation_delete_api, name='conversation_delete'),
    path('settings/', api.settings_api, name='settings'),
    path('memory/', api.memory_api, name='memory'),
    path('memory/<int:memory_id>/', api.memory_delete_api, name='memory_delete'),
    path('context/', api.context_api, name='context'),
    path('plans/', api.plans_api, name='plans'),
    path('plans/today/', api.today_api, name='today'),
    path('plans/generate/', api.generate_api, name='generate'),
    path('plans/<int:plan_id>/', api.plan_detail_api, name='plan_detail'),
    path('plans/<int:plan_id>/accept/', api.plan_accept_api, name='plan_accept'),
    path('plans/<int:plan_id>/archive/', api.plan_archive_api, name='plan_archive'),
    path('tasks/<int:task_id>/', api.task_api, name='task'),
    path('admin/stats/', api.admin_stats_api, name='admin_stats'),
]
