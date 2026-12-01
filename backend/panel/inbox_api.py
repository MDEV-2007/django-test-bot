"""Inbox: every queue that waits on a Super Admin, in one response.

Each queue is a count plus the age of its oldest item, so the panel can show one list and
sidebar badges instead of the admin visiting eight pages. Counts only, no rows: the queue's
own page still does the work (approve, reject, resolve)."""
from django.db.models import Count, Min
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from accounts.panel_scopes import has_scope
from accounts.permissions import IsSuperAdmin
from b2b_ads.models import AdDeposit, EduCenterCampaign, LeadDispute
from core.models import EducationCenter
from intelligence.models import TopicSuggestion
from premium.models import Payment
from tests_app import explanation_drafts as drafts
from tests_app.models import Question, QuestionReport

# (key, label, href, queryset, field holding when the item entered the queue or None, scope)
QUEUES = (
    ('payments', "To'lovlar", '/panel/payments?status=pending',
     lambda: Payment.objects.filter(status='pending'), 'created_at', 'finance'),
    ('ad_deposits', 'Reklama depozitlari', '/panel/ads/deposits',
     lambda: AdDeposit.objects.filter(status='pending'), 'created_at', 'ads'),
    ('lead_disputes', "Lid e'tirozlari", '/panel/ads/fraud',
     lambda: LeadDispute.objects.filter(status='open'), 'created_at', 'ads'),
    ('advertisers', 'Reklama beruvchilar', '/panel/advertisers',
     lambda: EducationCenter.objects.filter(owner__isnull=False, status='pending'), 'created_at', 'ads'),
    ('campaigns', 'Kampaniyalar moderatsiyasi', '/panel/campaigns',
     lambda: EduCenterCampaign.objects.filter(review_status='pending_review'), 'submitted_at', 'ads'),
    ('question_reports', 'Savol shikoyatlari', '/panel/question-reports',
     lambda: QuestionReport.objects.filter(status=QuestionReport.STATUS_OPEN), 'created_at', 'content'),
    ('explanation_drafts', 'AI izoh qoralamalari', '/panel/explanation-drafts',
     lambda: Question.objects.filter(explanation_draft_status=drafts.PENDING), None, 'content'),
    ('topic_suggestions', 'Mavzu takliflari', '/panel/topic-tagging',
     lambda: TopicSuggestion.objects.filter(status=TopicSuggestion.PENDING), 'created_at', 'content'),
)


@api_view(['GET'])
@permission_classes([IsSuperAdmin])
def inbox_api(request):
    items = []
    profile = request.user.profile
    for key, label, href, qs, since_field, scope in QUEUES:
        if not has_scope(profile, scope):
            continue
        agg = {'n': Count('id')}
        if since_field:
            agg['oldest'] = Min(since_field)
        row = qs().aggregate(**agg)
        oldest = row.get('oldest')
        items.append({
            'key': key, 'label': label, 'href': href, 'count': row['n'],
            'oldest': oldest.isoformat() if oldest else None,
        })
    return Response({'total': sum(i['count'] for i in items), 'items': items})
