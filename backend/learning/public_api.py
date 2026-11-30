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


def _question_payloads(qs, limit=SAMPLE_QUESTIONS):
    out = []
    for q in qs.prefetch_related('choices').order_by('id')[:limit]:
        choices = list(q.choices.all())
        correct = next((c.text for c in choices if c.is_correct), '')
        if not correct:
            continue
        out.append({
            'id': q.id,
            'body': sanitize_rich_html(q.body or ''),
            'options': [c.text for c in choices],
            'correct': correct,
            'explanation': sanitize_rich_html(q.explanation or ''),
            'source': getattr(q, 'source', ''),
        })
    return out


def _subjects_with_questions():
    from tests_app.models import Subject
    pool = _public_questions().values('id')
    return (Subject.objects.annotate(n=Count('questions', filter=Q(questions__in=pool)))
            .filter(n__gte=MIN_QUESTIONS).order_by('order', 'name'))


@cache_page(600)
@api_view(['GET'])
@authentication_classes([])
@permission_classes([AllowAny])
def public_subjects_api(request):
    return Response({'subjects': [{'slug': s.slug, 'name': s.name, 'question_count': s.n}
                                  for s in _subjects_with_questions()]})


@cache_page(600)
@api_view(['GET'])
@authentication_classes([])
@permission_classes([AllowAny])
def public_subject_api(request, slug):
    subject = get_object_or_404(_subjects_with_questions(), slug=slug)
    topics = [{'slug': t.slug, 'title': t.title, 'question_count': t.n}
              for t in _topics_with_questions().filter(subject=subject)]
    # Izohli savollar birinchi: sahifa javob bilan birga "nega" ni ham ko'rsatsin.
    qs = _public_questions().filter(subject=subject)
    with_expl = _question_payloads(qs.exclude(explanation=''))
    sample = with_expl + _question_payloads(qs.filter(explanation=''), SAMPLE_QUESTIONS - len(with_expl))
    return Response({
        'slug': subject.slug, 'name': subject.name, 'question_count': subject.n,
        'topics': topics, 'questions': sample[:SAMPLE_QUESTIONS],
    })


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
    questions = _question_payloads(_public_questions().filter(topic=topic))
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


# ── Ochiq test to'plamlari (e'lon qilingan bepul mashq testlari) ─────────────
# Prodda savollarning ko'pi mavzuga bog'lanmagan, lekin aniq nomli to'plamlarda turibdi
# ("Ona tili va adabiyot — Milliy sertifikat namunaviy mock" kabi) — bu nomlar qidiruv iborasining o'zi.

def _public_testsets():
    from tests_app.models import TestSet
    pool = _public_questions().values('id')
    return (TestSet.objects.filter(is_published=True, is_live_mock=False, is_premium=False, is_random=False,
                                   is_archived=False)
            .annotate(n=Count('questions', filter=Q(questions__in=pool), distinct=True))
            .filter(n__gte=MIN_QUESTIONS).select_related('subject').order_by('subject__name', 'title'))


def _testset_slug(ts):
    from django.utils.text import slugify
    title = ts.title.replace("'", '').replace('ʻ', '').replace('’', '')
    words = slugify(title.replace('–', '-').replace('—', '-'))  # "14–21-mavzular" -> 14-21, not 1421
    if len(words) > 80:
        words = words[:81].rsplit('-', 1)[0]  # cut at a word boundary
    return f"{ts.id}-{words}".rstrip('-')


@cache_page(600)
@api_view(['GET'])
@authentication_classes([])
@permission_classes([AllowAny])
def public_testsets_api(request):
    return Response({'testsets': [{
        'slug': _testset_slug(t), 'title': t.title, 'subject': t.subject.name if t.subject else '',
        'subject_slug': t.subject.slug if t.subject else '', 'question_count': t.n,
    } for t in _public_testsets()]})


@cache_page(600)
@api_view(['GET'])
@authentication_classes([])
@permission_classes([AllowAny])
def public_testset_api(request, slug):
    """`slug` — "<id>-<nom>"; faqat id hisobga olinadi, frontend canonical manzilni qaytaradi."""
    head = str(slug).split('-', 1)[0]
    if not head.isdigit():
        return Response({'detail': 'Topilmadi'}, status=404)
    ts = get_object_or_404(_public_testsets(), pk=int(head))
    qs = _public_questions().filter(test_sets=ts)
    with_expl = _question_payloads(qs.exclude(explanation=''))
    sample = with_expl + _question_payloads(qs.filter(explanation=''), SAMPLE_QUESTIONS - len(with_expl))
    return Response({
        'slug': _testset_slug(ts), 'title': ts.title,
        'subject': ts.subject.name if ts.subject else '', 'subject_slug': ts.subject.slug if ts.subject else '',
        'description': ts.description, 'duration_minutes': ts.duration_minutes,
        'question_count': ts.n, 'questions': sample[:SAMPLE_QUESTIONS],
    })
