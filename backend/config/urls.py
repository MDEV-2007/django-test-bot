"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path, include

from accounts.admin_mfa import admin_mfa_enroll_view, admin_mfa_verify_view
from config.health import healthz
from config.csp_report import csp_report
from config.ops_alerts import sentry_webhook
from learning import public_api as learning_public_api

urlpatterns = [
    # Docker healthcheck (konteyner ichidan chaqiriladi; nginx bu manzilni tashqariga
    # ochmaydi — u /api, /telegram, /admin dan tashqari hammasini frontendga yuboradi).
    path('healthz', healthz),
    path('api/health/', healthz),
    # Sentry -> ops Telegram relay; the path token is the only auth (see ops_alerts.py).
    path('api/ops/sentry-webhook/<str:token>/', sentry_webhook),
    path('api/csp-report/', csp_report),

    path('admin/mfa/enroll/', admin_mfa_enroll_view, name='admin_mfa_enroll'),
    path('admin/mfa/verify/', admin_mfa_verify_view, name='admin_mfa_verify'),
    path('admin/', admin.site.urls),

    # JSON API for the Next.js frontend (frontend/). Django endi FAQAT backend:
    # shablonlar va sahifa marshrutlari olib tashlandi, butun UI Next.js tomonida.
    path('api/auth/', include('accounts.api_urls')),
    path('api/v1/b2b/', include('b2b_ads.urls')),
    path('api/v1/advertiser/', include('b2b_ads.advertiser_urls')),
    path('api/v1/ads-admin/', include('b2b_ads.billing_admin_urls')),
    path('api/v1/partners/', include('partners.api_urls')),
    path('api/v1/system/', include('core.urls')),
    path('api/review/', include('intelligence.review_urls')),
    path('api/dashboard/', include('dashboard.api_urls')),
    path('api/tests/', include('tests_app.api_urls')),
    path('api/v1/sprint/', include('sprint.urls')),
    path('api/v1/loop/', include('learning_loop.urls')),
    path('api/growth/', include('growth.urls')),
    path('api/leaderboard/', include('leaderboard.api_urls')),
    path('api/battles/', include('battles.api_urls')),
    path('api/shop/', include('shop.api_urls')),
    path('api/premium/', include('premium.api_urls')),
    path('api/public/topics/', learning_public_api.public_topics_api, name='public_topics'),
    path('api/public/subjects/', learning_public_api.public_subjects_api, name='public_subjects'),
    path('api/public/testsets/', learning_public_api.public_testsets_api, name='public_testsets'),
    path('api/public/testsets/<str:slug>/', learning_public_api.public_testset_api, name='public_testset'),
    path('api/public/subjects/<str:slug>/', learning_public_api.public_subject_api, name='public_subject'),
    path('api/public/topics/<str:slug>/', learning_public_api.public_topic_api, name='public_topic'),
    path('api/mock-events/', include('mockevents.api_urls')),
    path('api/classroom/', include('classroom.api_urls')),
    path('api/learning/', include('learning.api_urls')),
    path('api/tutor/', include('tutor.urls')),
    path('api/teacher/', include('teacher.api_urls')),
    path('api/panel/', include('panel.api_urls')),
    path('api/games/', include('games.api_urls')),
    path('api/analytics/', include('analytics.api_urls')),
    # EduIntelligence uchun faqat o'qiladigan, HMAC-imzoli eksport (sozlanmasa 404).
    path('api/eduexport/v1/', include('eduexport.urls')),

    # Telegram webhook — bot serverdan to'g'ridan-to'g'ri chaqiradi.
    path('telegram/', include('telegrambot.urls')),
    path('ckeditor5/', include('django_ckeditor_5.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
