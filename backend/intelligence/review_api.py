"""Review queue for subject experts (SubjectReviewer): AI topic suggestions and AI
explanation drafts of their own subjects only. Approving is the expert's call; the
queue never shows other subjects."""
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view
from rest_framework.response import Response

from core.html_sanitize import sanitize_rich_html
from tests_app import explanation_drafts as drafts
from tests_app.models import Question

from . import topic_suggest
from .models import SubjectReviewer, TopicSuggestion

PAGE = 20


def _subject_ids(user):
    return list(SubjectReviewer.objects.filter(user=user).values_list('subject_id', flat=True))


def _question_payload(q):
    choices = list(q.choices.all())
    return {'question_id': q.id, 'subject': q.subject.name if q.subject else '',
            'body': sanitize_rich_html(q.body or ''), 'options': [c.text for c in choices],
            'correct': next((c.text for c in choices if c.is_correct), '')}


@api_view(['GET'])
def review_queue_api(request):
    subject_ids = _subject_ids(request.user)
    if not subject_ids:
        return Response({'error': "Sizga tekshirish huquqi berilmagan."}, status=403)
    suggestions = (TopicSuggestion.objects.filter(status=TopicSuggestion.PENDING, question__subject_id__in=subject_ids)
                   .select_related('question__subject').prefetch_related('question__choices').order_by('question_id'))
    explanations = (Question.objects.filter(subject_id__in=subject_ids, explanation_draft_status=drafts.PENDING)
                    .select_related('subject').prefetch_related('choices').order_by('id'))
    topics = {}
    for s in {x.question.subject for x in suggestions[:PAGE]}:
        topics[s.id] = [{'id': t.id, 'title': t.title} for t in topic_suggest.topics_for(s)]
    return Response({
        'topic_items': [{**_question_payload(s.question), 'id': s.id, 'subject_id': s.question.subject_id,
                         'suggested_topic_id': s.suggested_topic_id} for s in suggestions[:PAGE]],
        'explanation_items': [{**_question_payload(q), 'draft': q.explanation_draft} for q in explanations[:PAGE]],
        'topics': topics,
        'pending': {'topics': suggestions.count(), 'explanations': explanations.count()},
    })


@api_view(['POST'])
def review_topic_api(request, pk):
    suggestion = get_object_or_404(TopicSuggestion.objects.select_related('question'), pk=pk,
                                   question__subject_id__in=_subject_ids(request.user))
    topic = None
    if request.data.get('topic_id') is not None:
        from learning.models import Topic
        topic = get_object_or_404(Topic, pk=request.data.get('topic_id'))
    try:
        topic_suggest.review(suggestion, request.data.get('action'), request.user, topic=topic)
    except ValueError as exc:
        return Response({'ok': False, 'error': str(exc)}, status=400)
    return Response({'ok': True})


@api_view(['POST'])
def review_explanation_api(request, question_id):
    question = get_object_or_404(Question, pk=question_id, explanation_draft_status=drafts.PENDING,
                                 subject_id__in=_subject_ids(request.user))
    action = request.data.get('action')
    if action == 'approve':
        text = request.data.get('text')
        try:
            drafts.approve(question, str(text)[:2000] if text is not None else None)
        except ValueError as exc:
            return Response({'ok': False, 'error': str(exc)}, status=400)
    elif action == 'reject':
        drafts.reject(question)
    else:
        return Response({'ok': False, 'error': "action 'approve' yoki 'reject'."}, status=400)
    return Response({'ok': True})
