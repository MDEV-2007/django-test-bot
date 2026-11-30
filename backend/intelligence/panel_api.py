"""Super Admin panel: review AI topic suggestions and rebuild the Learner Twin."""
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounts.permissions import IsSuperAdmin
from core.background import submit
from core.html_sanitize import sanitize_rich_html
from learning.models import Topic
from tests_app.models import Attempt, Question, Subject

from . import topic_suggest
from .models import TopicSuggestion
from .twin import rebuild

PAGE = 25


def _int(value, default=None):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


@api_view(['GET'])
@permission_classes([IsAuthenticated, IsSuperAdmin])
def topic_suggestions_api(request):
    """Subjects with tagging progress; for ?subject_id=, its topics and pending suggestions."""
    subjects = [{
        'id': s.id, 'name': s.name, 'topics': s.n_topics,
        'untagged': s.n_untagged,
        'pending': TopicSuggestion.objects.filter(status=TopicSuggestion.PENDING, question__subject=s).count(),
    } for s in Subject.objects.annotate(
        n_topics=Count('topics', distinct=True),
        n_untagged=Count('questions', filter=Q(questions__topic__isnull=True, questions__is_archived=False),
                         distinct=True),
    ).order_by('-n_untagged')]
    subject = Subject.objects.filter(pk=_int(request.query_params.get('subject_id'))).first()
    if subject is None:
        return Response({'subjects': subjects, 'subject': None, 'topics': [], 'items': []})

    pending = (TopicSuggestion.objects.filter(status=TopicSuggestion.PENDING, question__subject=subject)
               .select_related('question', 'suggested_topic').prefetch_related('question__choices')
               .order_by('suggested_topic__order', 'question_id'))
    items = [{
        'id': s.id,
        'question_id': s.question_id,
        'body': sanitize_rich_html(s.question.body or ''),
        'options': [c.text for c in s.question.choices.all()],
        'correct': next((c.text for c in s.question.choices.all() if c.is_correct), ''),
        'sets': list(s.question.test_sets.filter(is_random=False).values_list('title', flat=True)[:3]),
        'suggested_topic_id': s.suggested_topic_id,
    } for s in pending[:PAGE]]
    return Response({
        'subjects': subjects,
        'subject': {'id': subject.id, 'name': subject.name,
                    'remaining': topic_suggest.candidates(subject).count()},
        'topics': [{'id': t.id, 'title': t.title} for t in topic_suggest.topics_for(subject)],
        'items': items,
    })


@api_view(['POST'])
@permission_classes([IsAuthenticated, IsSuperAdmin])
def topic_suggestions_generate_api(request):
    """Queue AI suggestions for up to {limit} (<= 25) questions of {subject_id}."""
    subject = get_object_or_404(Subject, pk=_int(request.data.get('subject_id')))
    if not Topic.objects.filter(subject=subject).exists():
        return Response({'ok': False, 'error': "Bu fanda mavzular yo'q — avval mavzular ro'yxatini qo'shing."},
                        status=400)
    limit = max(1, min(_int(request.data.get('limit'), 10), PAGE))
    queued = submit(topic_suggest.generate, subject, limit)
    return Response({'ok': bool(queued), 'limit': limit}, status=202 if queued else 503)


@api_view(['POST'])
@permission_classes([IsAuthenticated, IsSuperAdmin])
def topic_suggestion_review_api(request, pk):
    """{action: 'accept' | 'reject', topic_id?} — topic_id overrides the AI choice."""
    suggestion = get_object_or_404(TopicSuggestion.objects.select_related('question'), pk=pk)
    topic = None
    if request.data.get('topic_id') is not None:
        topic = get_object_or_404(Topic, pk=_int(request.data.get('topic_id')))
    try:
        topic_suggest.review(suggestion, request.data.get('action'), request.user, topic=topic)
    except ValueError as exc:
        return Response({'ok': False, 'error': str(exc)}, status=400)
    return Response({'ok': True})


def _rebuild_all():
    for pid in Attempt.objects.filter(is_completed=True).values_list('profile_id', flat=True).distinct():
        rebuild(pid)


@api_view(['POST'])
@permission_classes([IsAuthenticated, IsSuperAdmin])
def twin_rebuild_api(request):
    """Recompute every learner's Twin in the background (after new topics were accepted)."""
    queued = submit(_rebuild_all)
    return Response({'ok': bool(queued)}, status=202 if queued else 503)
