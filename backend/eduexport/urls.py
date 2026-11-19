from django.urls import path

from .views import export_view

urlpatterns = [
    path('<str:dataset>', export_view, name='eduexport'),
]
