from django.urls import path

from . import api, report_api, cefr_api

app_name = 'tests_api'

urlpatterns = [
    path('', api.center_api, name='center'),
    path('<int:test_id>/lobby/', api.mock_lobby_api, name='mock_lobby'),
    path('<int:test_id>/register/', api.mock_register_api, name='mock_register'),
    path('<int:test_id>/leaderboard/', api.mock_leaderboard_api, name='mock_leaderboard'),
    path('<int:test_id>/remind/', api.toggle_mock_reminder_api, name='mock_remind'),
    path('<int:test_id>/broadcast/', api.mock_broadcast_api, name='mock_broadcast'),
    path('<int:test_id>/start/', api.start_test_api, name='start'),
    path('start-random/', api.start_random_test_api, name='start_random'),
    path('start-mistakes/', api.start_mistakes_test_api, name='start_mistakes'),
    path('mistakes-summary/', api.mistakes_summary_api, name='mistakes_summary'),
    path('questions/<int:question_id>/report/', report_api.report_question_api, name='report_question'),
    path('attempts/<int:attempt_id>/question/', api.question_api, name='question'),
    path('attempts/<int:attempt_id>/answer/', api.answer_api, name='answer'),
    path('attempts/<int:attempt_id>/finish/', api.finish_api, name='finish'),
    # CEFR imtihon ekrani: butun urinish bitta so'rovda (partlar + matn/audio + savollar).
    path('attempts/<int:attempt_id>/exam/', cefr_api.exam_api, name='exam'),
    path('attempts/<int:attempt_id>/exam/answer/', cefr_api.exam_answer_api, name='exam_answer'),
    path('attempts/<int:attempt_id>/annotations/', cefr_api.annotations_api, name='annotations'),
    path('attempts/<int:attempt_id>/exam/audio-play/', cefr_api.audio_play_api, name='exam_audio_play'),
    path('attempts/<int:attempt_id>/writing-review/', cefr_api.writing_review_api, name='writing_review'),
    path('attempts/<int:attempt_id>/feedback/', api.feedback_api, name='feedback'),
    path('attempts/<int:attempt_id>/survey/', api.exam_survey_api, name='exam_survey'),
    # Telegram Story: havolani egasi oladi, rasmni esa Telegram serverlari imzo bilan
    # (autentifikatsiyasiz) yuklab oladi.
    path('attempts/<int:attempt_id>/story-link/', api.story_link_api, name='story_link'),
    # Kengaytmasiz (`.png` emas): frontend proksisi Django uslubidagi yakuniy slashni
    # qo'shadi, `story.png/` esa hech qanday marshrutga tushmay 404 berardi.
    path('attempts/<int:attempt_id>/story/', api.story_image_api, name='story_image'),
    path('history/', api.history_api, name='history'),
    path('revision/', api.revision_api, name='revision'),
    path('revision/<int:item_id>/check/', api.revision_check_api, name='revision_check'),
    path('attempts/<int:attempt_id>/tab-switch/', api.report_tab_switch_api, name='report_tab_switch'),
    # Real BMB Stress Simulyatori (Hardcore Exam Mode)
    path('stress-config/', api.stress_config_api, name='stress_config'),
    path('start-stress/', api.start_stress_test_api, name='start_stress'),
    path('attempts/<int:attempt_id>/bubble-answer/', api.bubble_answer_api, name='bubble_answer'),
]
