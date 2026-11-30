"""Ochiq (loginsiz) mavzu sahifalari uchun API — qidiruv va AI qidiruv tizimlari (ChatGPT va b.)
o'qiy oladigan kontent. Faqat mashq savollari: jonli/premium mock va arxivdagilar hech qachon
chiqmaydi (tests_app.services.question_pool.practice_question_pool)."""
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import cache_page
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from core.html_sanitize import sanitize_rich_html
from tests_app.models import Question
from tests_app.services.question_pool import practice_question_pool

from .models import Topic

MIN_QUESTIONS = 5
SAMPLE_QUESTIONS = 10


def _public_questions():
    return practice_question_pool().filter(is_archived=False, question_type__in=Question.SINGLE_ANSWER_TYPES)


def _topics_with_questions():
    pool = _public_questions().values('id')
    return (Topic.objects.annotate(n=Count('questions', filter=Q(questions__in=pool)))
            .filter(n__gte=MIN_QUESTIONS).select_related('subject').order_by('subject__name', 'title'))


@cache_page(600)
@api_view(['GET'])
@authentication_classes([])
@permission_classes([AllowAny])
def public_topics_api(request):
    return Response({'topics': [{
        'slug': t.slug, 'title': t.title,
        'subject': t.subject.name if t.subject else '',
        'question_count': t.n,
    } for t in _topics_with_questions()]})


@cache_page(600)
@api_view(['GET'])
@authentication_classes([])
@permission_classes([AllowAny])
def public_topic_api(request, slug):
    topic = get_object_or_404(_topics_with_questions(), slug=slug)
    sheet = getattr(topic, 'cheat_sheet', None)
    facts = [p for p in (getattr(sheet, 'core_pills', None) or []) if isinstance(p, dict) and p.get('term')]
    traps = [t for t in (getattr(sheet, 'exam_traps', None) or []) if isinstance(t, dict) and t.get('correct')]
    questions = []
    for q in (_public_questions().filter(topic=topic).prefetch_related('choices').order_by('id')[:SAMPLE_QUESTIONS]):
        choices = list(q.choices.all())
        correct = next((c.text for c in choices if c.is_correct), '')
        if not correct:
            continue
        questions.append({
            'id': q.id,
            'body': sanitize_rich_html(q.body or ''),
            'options': [c.text for c in choices],
            'correct': correct,
            'explanation': sanitize_rich_html(q.explanation or ''),
            'source': getattr(q, 'source', ''),  # PR #11 dan keyin to'ldiriladi
        })
    return Response({
        'slug': topic.slug, 'title': topic.title,
        'subject': topic.subject.name if topic.subject else '',
        'description': topic.description,
        'question_count': topic.n,
        'facts': [{'term': p['term'], 'definition': p.get('definition', '')} for p in facts[:12]],
        'traps': [{'wrong': t.get('wrong', ''), 'correct': t['correct'], 'explanation': t.get('explanation', '')}
                  for t in traps[:5]],
        'questions': questions,
    })
