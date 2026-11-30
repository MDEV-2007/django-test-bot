"""Savol xatosi xabarlari: o'quvchi yuboradi (/api/tests/questions/<id>/report/), Super Admin
panelda ko'rib chiqadi (/api/panel/question-reports/...)."""
from django.db import IntegrityError, transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from accounts.models import ensure_profile_for_user
from accounts.permissions import IsSuperAdmin
from core.html_sanitize import sanitize_rich_html

from .models import Question, QuestionReport

REASONS = {key for key, _ in QuestionReport.REASON_CHOICES}


class _ReportThrottle(ScopedRateThrottle):
    scope = 'quiz_session'


@api_view(['POST'])
@permission_classes([IsAuthenticated])
@throttle_classes([_ReportThrottle])
def report_question_api(request, question_id):
    question = get_object_or_404(Question, pk=question_id, is_archived=False)
    reason = request.data.get('reason') if isinstance(request.data, dict) else None
    if reason not in REASONS:
        return Response({'ok': False, 'error': "Sababni tanlang."}, status=400)
    message = str(request.data.get('message') or '').strip()[:500]
    profile = ensure_profile_for_user(request.user)
    try:
        with transaction.atomic():
            QuestionReport.objects.create(question=question, profile=profile, reason=reason, message=message)
    except IntegrityError:
        # Shu savol uchun ochiq xabar allaqachon bor — takror yozilmaydi.
        return Response({'ok': True, 'duplicate': True})
    return Response({'ok': True, 'duplicate': False}, status=201)


@api_view(['GET'])
@permission_classes([IsAuthenticated, IsSuperAdmin])
def panel_question_reports_api(request):
    """Ochiq (yoki ?status=fixed|rejected) xabarlar savol bo'yicha guruhlangan: eng ko'p xabar
    qilingan savol birinchi."""
    status = request.GET.get('status', QuestionReport.STATUS_OPEN)
    reports = QuestionReport.objects.filter(status=status)
    by_question = list(reports.values('question').annotate(n=Count('id')).order_by('-n')[:100])
    questions = Question.objects.in_bulk([r['question'] for r in by_question])
    items = []
    for row in by_question:
        q = questions.get(row['question'])
        if q is None:
            continue
        rows = reports.filter(question=q).values('id', 'reason', 'message', 'created_at')[:20]
        items.append({
            'question_id': q.id,
            'body': sanitize_rich_html(q.body or ''),
            'source': q.source,
            'verified_at': q.verified_at.isoformat() if q.verified_at else None,
            'count': row['n'],
            'reports': [{**r, 'created_at': r['created_at'].isoformat()} for r in rows],
        })
    return Response({'status': status, 'items': items})


@api_view(['POST'])
@permission_classes([IsAuthenticated, IsSuperAdmin])
def panel_question_report_resolve_api(request, question_id):
    """Savolning barcha ochiq xabarlarini yopadi: {status: 'fixed'|'rejected', source?, verify?}.
    `verify: true` — savol tekshirildi deb belgilanadi (kim va qachon)."""
    question = get_object_or_404(Question, pk=question_id)
    status = request.data.get('status')
    if status not in (QuestionReport.STATUS_FIXED, QuestionReport.STATUS_REJECTED):
        return Response({'ok': False, 'error': "status 'fixed' yoki 'rejected' bo'lishi kerak."}, status=400)
    now = timezone.now()
    with transaction.atomic():
        closed = QuestionReport.objects.filter(question=question, status=QuestionReport.STATUS_OPEN).update(
            status=status, resolved_by=request.user, resolved_at=now)
        fields = []
        if 'source' in request.data:
            question.source = str(request.data.get('source') or '').strip()[:255]
            fields.append('source')
        if request.data.get('verify') in (True, 'true', '1', 1):
            question.verified_by, question.verified_at = request.user, now
            fields += ['verified_by', 'verified_at']
        if fields:
            question.save(update_fields=fields)
    return Response({'ok': True, 'closed': closed})


# ── AI qoralama izohlar (panel) ──────────────────────────────────────────────

@api_view(['GET'])
@permission_classes([IsAuthenticated, IsSuperAdmin])
def panel_explanation_drafts_api(request):
    from . import explanation_drafts as drafts
    qs = Question.objects.filter(explanation_draft_status=drafts.PENDING).prefetch_related('choices').order_by('id')
    items = [{
        'question_id': q.id,
        'body': sanitize_rich_html(q.body or ''),
        'options': [c.text for c in q.choices.all()],
        'correct': next((c.text for c in q.choices.all() if c.is_correct), ''),
        'draft': q.explanation_draft,
    } for q in qs[:20]]
    return Response({'pending': qs.count(), 'remaining': drafts.candidates().count(), 'items': items})


@api_view(['POST'])
@permission_classes([IsAuthenticated, IsSuperAdmin])
def panel_explanation_draft_review_api(request, question_id):
    """{action: 'approve' | 'reject', text?} — tasdiqlashda (tahrirlangan) matn o'quvchiga ko'rinadi."""
    from . import explanation_drafts as drafts
    question = get_object_or_404(Question, pk=question_id, explanation_draft_status=drafts.PENDING)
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


@api_view(['POST'])
@permission_classes([IsAuthenticated, IsSuperAdmin])
def panel_explanation_drafts_generate_api(request):
    """Fonda {limit} (<= 20) ta yangi qoralama yozishni boshlaydi; natija keyingi ro'yxatda ko'rinadi."""
    from core.background import submit

    from . import explanation_drafts as drafts
    try:
        limit = max(1, min(int(request.data.get('limit', 10)), 20))
    except (TypeError, ValueError):
        limit = 10
    queued = submit(drafts.generate, limit)
    return Response({'ok': bool(queued), 'limit': limit}, status=202 if queued else 503)
