from django.urls import path

from . import api

app_name = 'learning_api'

urlpatterns = [
    path('', api.center_api, name='center'),
    path('toggle-bookmark/<int:lesson_id>/', api.toggle_bookmark_api, name='toggle_bookmark'),
    path('mentor/stream/', api.MentorStreamAPI.as_view(), name='mentor_stream'),
    path('flashcards/', api.flashcards_decks_api, name='flashcards_decks'),
    # `complete/` <str:deck_id> dan OLDIN: aks holda POST deck-detail (faqat GET) ga
    # tushib 405 qaytarardi — flashcard mukofoti hech qachon berilmagan.
    path('flashcards/complete/', api.flashcards_complete_api, name='flashcards_complete'),
    path('flashcards/<str:deck_id>/', api.flashcards_deck_detail_api, name='flashcards_deck_detail'),
    path('study/start/', api.study_session_start_api, name='study_session_start'),
    path('study/complete/', api.study_session_complete_api, name='study_session_complete'),
    path('reels/', api.reels_feed_api, name='reels_feed'),
    path('reels/create/', api.reels_create_user_question_api, name='reels_create_user_question'),
    path('reels/quiz/', api.reels_quiz_answer_api, name='reels_quiz_answer'),
    path('reels/<int:reel_id>/comments/', api.reels_comments_api, name='reels_comments'),
    path('reels/<int:reel_id>/react/', api.reels_react_api, name='reels_react'),
    path('feed/', api.community_feed_api, name='community_feed'),
    path('feed/create/', api.community_post_create_api, name='community_post_create'),
    path('feed/create-auto/', api.community_auto_post_api, name='community_create_auto'),
    path('feed/sos/', api.community_sos_from_question_api, name='community_sos_from_question'),
    path('feed/auto-post/', api.community_auto_post_api, name='community_auto_post'),
    path('feed/<int:post_id>/react/', api.community_post_react_api, name='community_post_react'),
    path('feed/<int:post_id>/comments/', api.community_post_comments_api, name='community_post_comments'),
    path('feed/<int:post_id>/delete/', api.community_post_delete_api, name='community_post_delete'),
    path('feed/<int:post_id>/pin/', api.community_post_pin_api, name='community_post_pin'),
    path('feed/<int:post_id>/vote-poll/', api.community_post_vote_poll_api, name='community_post_vote_poll'),
    path('feed/<int:post_id>/report/', api.community_post_report_api, name='community_post_report'),
    path('stories/', api.community_stories_api, name='community_stories'),
    path('stories/create/', api.community_story_create_api, name='community_story_create'),
    # Kutubxona (Library)
    path('library/', api.library_books_api, name='library_books'),
    path('library/<int:book_id>/', api.library_book_detail_api, name='library_book_detail'),
    path('library/<int:book_id>/bookmark/', api.library_book_bookmark_api, name='library_book_bookmark'),
    path('library/<int:book_id>/download/', api.library_book_download_api, name='library_book_download'),
]
