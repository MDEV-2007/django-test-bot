"""Cold-start diagnostic sprint API (Phase 2). Behind feature flag 'diagnostic_sprint'."""
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle


class DiagnosticThrottle(SimpleRateThrottle):
    scope = 'diagnostic'

    def get_cache_key(self, request, view):
        if request.user.is_authenticated:
            return self.cache_format % {'scope': self.scope, 'ident': request.user.pk}
        return None

from tests_app.models import Question, Subject

from intelligence.diagnostic import build_diagnostic, needs_diagnostic, score_diagnostic


def _flag_on():
    try:
        from premium.entitlements import flag_enabled
        return flag_enabled('diagnostic_sprint')
    except Exception:
        return False


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def diagnostic_check_api(request):
    """Check if learner needs diagnostic for a subject. ?subject_id=N"""
    if not _flag_on():
        return Response({'needed': False})
    subject = get_object_or_404(Subject, pk=request.query_params.get('subject_id'))
    profile = getattr(request.user, 'profile', None)
    if profile is None:
        return Response({'needed': False})
    return Response({'needed': needs_diagnostic(profile, subject)})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
@throttle_classes([DiagnosticThrottle])
def diagnostic_start_api(request):
    """Build a diagnostic sprint for a subject. {subject_id: N}"""
    if not _flag_on():
        return Response({'error': 'Diagnostic sprint hozircha yoqilmagan.'}, status=403)
    subject = get_object_or_404(Subject, pk=request.data.get('subject_id'))
    question_ids = build_diagnostic(subject)
    if question_ids is None:
        return Response({'error': 'Yetarli kalibrlangan savollar mavjud emas.'}, status=400)
    questions = Question.objects.filter(id__in=question_ids).prefetch_related('choices')
    items = [{
        'id': q.id,
        'body': q.body or '',
        'options': [{'id': c.id, 'text': c.text} for c in q.choices.all()],
    } for q in questions]
    return Response({'question_ids': question_ids, 'items': items})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
@throttle_classes([DiagnosticThrottle])
def diagnostic_score_api(request):
    """Score diagnostic answers and seed Twin. {question_ids: [...], answers: [{question_id, is_correct}, ...]}"""
    if not _flag_on():
        return Response({'error': 'Diagnostic sprint hozircha yoqilmagan.'}, status=403)
    profile = getattr(request.user, 'profile', None)
    if profile is None:
        return Response({'error': 'Profil topilmadi.'}, status=400)
    question_ids = request.data.get('question_ids', [])
    answers = [(a['question_id'], a['is_correct']) for a in request.data.get('answers', [])]
    result = score_diagnostic(profile, question_ids, answers)
    return Response(result)
