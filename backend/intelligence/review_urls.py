from django.urls import path

from . import review_api

urlpatterns = [
    path('', review_api.review_queue_api, name='review_queue'),
    path('topic/<int:pk>/', review_api.review_topic_api, name='review_topic'),
    path('explanation/<int:question_id>/', review_api.review_explanation_api, name='review_explanation'),
]
