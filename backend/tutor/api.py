"""Ildiz AI API (/api/tutor/). Every view is scoped to request.user's own profile; object
ids from the URL are always looked up together with that profile (no IDOR)."""
import logging
from datetime import timedelta

from django.core.cache import cache
from django.db.models import Avg, Count, Q, Sum
from django.http import HttpResponse, HttpResponseBadRequest
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import ensure_profile_for_user
from accounts.permissions import IsChannelSubscribed, IsSuperAdmin
from core.streaming import sse_response

from . import chat
from .context import build_context, bust, tutor_settings
from .flags import tutor_enabled
from .models import (LearningPlan, LearningPlanTask, TutorConversation, TutorLesson, TutorMemory, TutorMessage,
                     TutorProfile)
from .plans import (PlanConflict, PlanError, accept_plan, archive_plan, delete_task, generate_plan,
                    serialize_plan, serialize_task, today_tasks, update_task, weekly_progress)

HISTORY_PAGE = 50
PLANS_PAGE = 20
logger = logging.getLogger(__name__)


class TutorEnabled(BasePermission):
    message = "Ildizbek hozircha yoqilmagan."

    def has_permission(self, request, view):
        return tutor_enabled(request.user)


TUTOR = [IsAuthenticated, TutorEnabled]


def _profile(request):
    return ensure_profile_for_user(request.user)


def _limits(request, profile):
    from premium.entitlements import ai_limits
    limits = ai_limits(profile)
    if request.user.is_staff or request.user.is_superuser:
        limits = {**limits, 'tier': 'staff'}
    return limits


def _chat_allowed(request, profile):
    from learning.services import _mentor_ai_allowed
    return _mentor_ai_allowed(request.user.id, limit=_limits(request, profile)['chat_per_day'])


def _over_daily(key, limit):
    full = f'{key}:{timezone.localdate().isoformat()}'
    try:
        n = cache.incr(full)
    except ValueError:
        cache.set(full, 1, 60 * 60 * 26)
        n = 1
    return n > limit


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def status_api(request):
    """Which Ildizbek features this learner can use; the frontend only mirrors this, every
    endpoint checks again."""
    from core import ai_models

    from .flags import flag_on
    enabled = tutor_enabled(request.user)
    if not enabled:
        return Response({'enabled': False})
    limits = _limits(request, _profile(request))
    multimodal = flag_on(request.user, 'ildizbek_multimodal') and limits['multimodal_per_day'] > 0
    return Response({
        'enabled': True, 'tier': limits['tier'],
        'lessons': flag_on(request.user, 'ildizbek_lessons'),
        'image': bool(multimodal and ai_models.task_available('vision')),
        'voice': bool(multimodal and ai_models.task_available('stt')),
        'multimodal_locked': flag_on(request.user, 'ildizbek_multimodal') and limits['multimodal_per_day'] == 0,
        'subjects': _subject_choices(_profile(request)),
    })


def _subject_choices(profile):
    """Subjects for the mentor's subject picker: the learner's own (target first, then by
    Twin data and recent tests) marked `mine`, then the rest."""
    from tests_app.models import Subject

    from .plans import _subjects
    mine = _subjects(profile)
    ids = {s.pk for s in mine}
    rest = [s for s in Subject.objects.order_by('order', 'name') if s.pk not in ids]
    return [{'id': s.pk, 'name': s.name, 'slug': s.slug, 'mine': s.pk in ids} for s in [*mine, *rest]]


class ChatStreamAPI(APIView):
    permission_classes = [*TUTOR, IsChannelSubscribed]

    def post(self, request):
        from learning.services import _mentor_rate_limited
        from tests_app.models import Subject
        if _mentor_rate_limited(request.user.id):
            return HttpResponse("Juda ko'p so'rov yubordingiz, biroz kuting.", status=429, content_type='text/plain')
        message = (request.data.get('message') or '').strip() if isinstance(request.data.get('message'), str) else ''
        if not message:
            return HttpResponseBadRequest('empty message')
        if len(message) > chat.MAX_MESSAGE_CHARS:
            return HttpResponseBadRequest('message too long')
        mode = request.data.get('mode') or None
        if mode is not None and mode not in chat.MODES:
            return HttpResponseBadRequest('unknown mode')
        profile = _profile(request)
        slug = request.data.get('subject')
        subject = (Subject.objects.filter(slug=slug).first() if isinstance(slug, str) and slug else None) \
            or profile.target_subject
        conversation = None
        conv_id = request.data.get('conversation')
        if conv_id is not None:
            # Scoped to the caller: another learner's thread id is a 404, never a write.
            conversation = TutorConversation.objects.filter(pk=conv_id, profile=profile).first()                 if isinstance(conv_id, int) else None
            if conversation is None:
                return HttpResponse('conversation not found', status=404, content_type='text/plain')
        # Quota is spent only where an LLM answer is written: notes never call it, plans have their own limit.
        intent, _ = chat.detect_intent(message)
        if intent == 'remember':
            allow_ai = False
        elif intent == 'plan':
            allow_ai = not _over_daily(f'tutor_plan_gen:{request.user.id}',
                                       _limits(request, profile)['plans_per_day'])
        else:
            allow_ai = _chat_allowed(request, profile)
        return sse_response(request, chat.stream_reply(profile, subject, message, allow_ai,
                                                       conversation=conversation, mode=mode))


@api_view(['GET', 'DELETE'])
@permission_classes(TUTOR)
def history_api(request):
    """GET ?conversation=<id>: one thread's messages. DELETE: every thread of the caller."""
    profile = _profile(request)
    if request.method == 'DELETE':
        TutorConversation.objects.filter(profile=profile).delete()
        TutorMessage.objects.filter(profile=profile).delete()
        return Response({'ok': True})
    qs = TutorMessage.objects.filter(profile=profile)
    conv_id = request.query_params.get('conversation')
    if conv_id is not None:
        if not conv_id.isdigit() or not TutorConversation.objects.filter(pk=conv_id, profile=profile).exists():
            return Response({'detail': 'not found'}, status=404)
        qs = qs.filter(conversation_id=conv_id)
    rows = list(qs.select_related('plan').order_by('-created_at', '-id')[:HISTORY_PAGE])
    return Response({'messages': [{
        'id': m.id, 'role': m.role, 'text': m.text, 'created_at': m.created_at,
        'plan_id': m.plan_id, 'plan_status': m.plan.status if m.plan_id else None,
    } for m in reversed(rows)]})


@api_view(['GET'])
@permission_classes(TUTOR)
def conversations_api(request):
    profile = _profile(request)
    # Explicit order: Meta.ordering is dropped in GROUP BY queries.
    rows = (TutorConversation.objects.filter(profile=profile).annotate(n=Count('messages'))
            .order_by('-updated_at', '-id')[:chat.MAX_CONVERSATIONS])
    return Response({'conversations': [
        {'id': c.id, 'title': c.title, 'updated_at': c.updated_at, 'message_count': c.n} for c in rows]})


@api_view(['DELETE'])
@permission_classes(TUTOR)
def conversation_delete_api(request, conversation_id):
    deleted, _ = TutorConversation.objects.filter(pk=conversation_id, profile=_profile(request)).delete()
    if not deleted:
        return Response({'detail': 'not found'}, status=404)
    return Response({'ok': True})


SETTINGS_FIELDS = ('goal', 'daily_minutes', 'exam_target', 'exam_date', 'explanation_style', 'reminders_enabled')


def _settings_payload(tp):
    return {f: getattr(tp, f) for f in SETTINGS_FIELDS}


@api_view(['GET', 'PATCH'])
@permission_classes(TUTOR)
def settings_api(request):
    profile = _profile(request)
    tp = tutor_settings(profile)
    if request.method == 'PATCH':
        data, errors = request.data, {}
        # Explicit whitelist: no other field can be set from the request (mass assignment).
        if 'goal' in data:
            tp.goal = str(data['goal'] or '').strip()[:200]
        if 'exam_target' in data:
            tp.exam_target = str(data['exam_target'] or '').strip()[:60]
        if 'daily_minutes' in data:
            m = data['daily_minutes']
            if type(m) is not int or not 10 <= m <= 240:
                errors['daily_minutes'] = "10-240 daqiqa"
            else:
                tp.daily_minutes = m
        if 'exam_date' in data:
            from datetime import datetime
            v = data['exam_date']
            try:
                tp.exam_date = datetime.strptime(v, '%Y-%m-%d').date() if v else None
            except (TypeError, ValueError):
                errors['exam_date'] = 'YYYY-MM-DD'
        if 'explanation_style' in data:
            if data['explanation_style'] not in dict(TutorProfile.STYLE_CHOICES):
                errors['explanation_style'] = "noto'g'ri qiymat"
            else:
                tp.explanation_style = data['explanation_style']
        if 'reminders_enabled' in data:
            tp.reminders_enabled = data['reminders_enabled'] is True
        if errors:
            return Response({'errors': errors}, status=400)
        tp.save()
        bust(profile.pk)
    return Response(_settings_payload(tp))


@api_view(['GET', 'POST'])
@permission_classes(TUTOR)
def memory_api(request):
    profile = _profile(request)
    if request.method == 'POST':
        text = str(request.data.get('text') or '').strip()[:300]
        if not text:
            return Response({'error': "Matn bo'sh"}, status=400)
        if not chat.remember(profile, text):
            return Response({'error': 'Eslatmalar chegarasi'}, status=400)
    return Response({'memories': [{'id': m.id, 'kind': m.kind, 'source': m.source, 'text': m.text,
                                   'created_at': m.created_at} for m in profile.tutor_memories.all()]})


@api_view(['DELETE'])
@permission_classes(TUTOR)
def memory_delete_api(request, memory_id):
    profile = _profile(request)
    deleted, _ = TutorMemory.objects.filter(pk=memory_id, profile=profile).delete()
    if not deleted:
        return Response({'error': 'Topilmadi'}, status=404)
    bust(profile.pk)
    return Response({'ok': True})


@api_view(['GET'])
@permission_classes(TUTOR)
def context_api(request):
    """Transparency: exactly what the tutor knows about the student, labelled by kind."""
    profile = _profile(request)
    return Response({'sections': [{k: s[k] for k in ('key', 'kind', 'source', 'text', 'as_of')}
                                  for s in build_context(profile, profile.target_subject)]})


@api_view(['GET'])
@permission_classes(TUTOR)
def today_api(request):
    profile = _profile(request)
    today = timezone.localdate()
    tasks = today_tasks(profile, today)
    plan = tasks[0].plan if tasks else None
    done = sum(t.status == 'completed' for t in tasks)
    proposed = LearningPlan.objects.filter(profile=profile, status='proposed', period_start__lte=today,
                                           period_end__gte=today).order_by('-created_at').first()
    return Response({
        'date': today.isoformat(),
        'plan': {'id': plan.id, 'title': plan.title, 'objective': plan.objective, 'plan_type': plan.plan_type,
                 'generated_by': plan.generated_by} if plan else None,
        'tasks': [serialize_task(profile, t, with_evidence=True) for t in tasks],
        'progress': {'completed': done, 'total': len(tasks),
                     'minutes_total': sum(t.duration_minutes for t in tasks),
                     'minutes_done': sum(t.duration_minutes for t in tasks if t.status == 'completed')},
        'proposed_plan_id': proposed.id if proposed else None,
        'plan_update': _plan_update(profile, today),
        'week': weekly_progress(profile, today),
    })


def _plan_update(profile, today):
    from .plans import plan_update
    try:
        return plan_update(profile, today)
    except Exception:
        logger.exception('tutor plan update check failed for profile %s', profile.pk)
        return None


@api_view(['GET'])
@permission_classes(TUTOR)
def plans_api(request):
    profile = _profile(request)
    qs = LearningPlan.objects.filter(profile=profile)
    status = request.query_params.get('status')
    if status in dict(LearningPlan.STATUS_CHOICES):
        qs = qs.filter(status=status)
    plan_type = request.query_params.get('type')
    if plan_type in dict(LearningPlan.TYPE_CHOICES):
        qs = qs.filter(plan_type=plan_type)
    try:
        page = max(1, int(request.query_params.get('page', 1)))
    except ValueError:
        page = 1
    qs = qs.annotate(n=Count('tasks'), done=Count('tasks', filter=Q(tasks__status='completed')),
                     minutes=Sum('tasks__duration_minutes'))
    rows = list(qs[(page - 1) * PLANS_PAGE: page * PLANS_PAGE + 1])
    return Response({
        'results': [{'id': p.id, 'plan_type': p.plan_type, 'status': p.status, 'title': p.title,
                     'period_start': p.period_start, 'period_end': p.period_end, 'created_at': p.created_at,
                     'progress': {'completed': p.done, 'total': p.n}, 'estimated_minutes': p.minutes or 0}
                    for p in rows[:PLANS_PAGE]],
        'page': page, 'has_next': len(rows) > PLANS_PAGE,
    })


@api_view(['POST'])
@permission_classes(TUTOR)
def generate_api(request):
    profile = _profile(request)
    plan_type = request.data.get('plan_type', 'daily')
    if _over_daily(f'tutor_plan_gen:{request.user.id}', _limits(request, profile)['plans_per_day']):
        return Response({'error': "Bugun juda ko'p reja tuzildi, ertaga urinib ko'ring."}, status=429)
    exam_date = None
    if request.data.get('exam_date'):
        from datetime import datetime
        try:
            exam_date = datetime.strptime(str(request.data['exam_date']), '%Y-%m-%d').date()
        except ValueError:
            return Response({'error': "Sana noto'g'ri"}, status=400)
    day = timezone.localdate() + timedelta(days=1 if request.data.get('for_tomorrow') is True else 0)
    try:
        # Has its own daily limit above; it does not spend the chat quota.
        plan = generate_plan(profile, plan_type, today=day,
                             exam_target=str(request.data.get('exam_target') or '')[:60], exam_date=exam_date,
                             use_ai=True)
    except PlanError as exc:
        return Response({'error': str(exc)}, status=400)
    return Response(serialize_plan(profile, plan), status=201)


def _plan_or_404(profile, plan_id):
    return LearningPlan.objects.filter(pk=plan_id, profile=profile).first()


@api_view(['GET', 'PATCH'])
@permission_classes(TUTOR)
def plan_detail_api(request, plan_id):
    profile = _profile(request)
    plan = _plan_or_404(profile, plan_id)
    if plan is None:
        return Response({'error': 'Topilmadi'}, status=404)
    if request.method == 'PATCH':
        if plan.status not in ('proposed', 'active'):
            return Response({'error': "Arxivdagi rejani o'zgartirib bo'lmaydi"}, status=400)
        if 'title' in request.data:
            plan.title = str(request.data['title'] or '').strip()[:120] or plan.title
        if 'objective' in request.data:
            plan.objective = str(request.data['objective'] or '').strip()[:300]
        plan.save(update_fields=['title', 'objective'])
        bust(profile.pk)
    return Response(serialize_plan(profile, plan, with_evidence=True))


@api_view(['POST'])
@permission_classes(TUTOR)
def plan_accept_api(request, plan_id):
    profile = _profile(request)
    try:
        plan = accept_plan(profile, plan_id, replace=request.data.get('replace') is True)
    except LearningPlan.DoesNotExist:
        return Response({'error': 'Topilmadi'}, status=404)
    except PlanConflict as exc:
        return Response({'error': str(exc), 'code': 'active_plan_exists'}, status=409)
    except PlanError as exc:
        return Response({'error': str(exc)}, status=400)
    return Response(serialize_plan(profile, plan))


@api_view(['POST'])
@permission_classes(TUTOR)
def plan_archive_api(request, plan_id):
    profile = _profile(request)
    try:
        plan = archive_plan(profile, plan_id)
    except LearningPlan.DoesNotExist:
        return Response({'error': 'Topilmadi'}, status=404)
    return Response({'ok': True, 'status': plan.status})


@api_view(['PATCH', 'DELETE'])
@permission_classes(TUTOR)
def task_api(request, task_id):
    profile = _profile(request)
    try:
        if request.method == 'DELETE':
            delete_task(profile, task_id)
            return Response({'ok': True})
        data = {k: request.data[k] for k in ('status', 'duration_minutes', 'priority', 'scheduled_date')
                if k in request.data}
        task = update_task(profile, task_id, data)
    except LearningPlanTask.DoesNotExist:
        return Response({'error': 'Topilmadi'}, status=404)
    except PlanError as exc:
        return Response({'error': str(exc)}, status=400)
    task = LearningPlanTask.objects.select_related('plan', 'subject', 'topic').get(pk=task.pk)
    return Response(serialize_task(profile, task, with_evidence=True))


def _pct(values, q):
    if not values:
        return None
    values = sorted(values)
    return values[min(len(values) - 1, int(q * len(values)))]


QUALITY_SAMPLE = 5000


def _quality_stats(since):
    """Latency, cost, fallback share per AI endpoint and lesson outcomes. Engagement and
    model speed are not learning; learning gain is read from the Twin event log."""
    from panel.models import AIUsageLog

    from .lessons import learning_gain
    rows = list(AIUsageLog.objects.filter(created_at__gte=since, endpoint__startswith='tutor_')
                .order_by('-created_at').values('endpoint', 'response_time_ms', 'first_token_ms', 'success',
                                                'estimated_cost_usd', 'error_message')[:QUALITY_SAMPLE])
    by = {}
    for r in rows:
        by.setdefault(r['endpoint'], []).append(r)
    endpoints = {}
    for ep, items in by.items():
        lat = [r['response_time_ms'] for r in items]
        ttfb = [r['first_token_ms'] for r in items if r['first_token_ms'] is not None]
        endpoints[ep] = {
            'requests': len(items),
            'failed_share': round(sum(not r['success'] for r in items) / len(items), 3),
            'estimated_tokens_share': round(sum('estimated' in (r['error_message'] or '') for r in items) / len(items), 3),
            'latency_ms_p50': _pct(lat, 0.5), 'latency_ms_p95': _pct(lat, 0.95),
            'first_token_ms_p50': _pct(ttfb, 0.5), 'first_token_ms_p95': _pct(ttfb, 0.95),
            'cost_usd': round(sum(r['estimated_cost_usd'] or 0 for r in items), 4),
        }
    lessons = TutorLesson.objects.filter(created_at__gte=since)
    states = dict(lessons.values_list('state').annotate(n=Count('id')))
    checks = lessons.aggregate(total=Sum('checks_total'), correct=Sum('checks_correct'))
    sessions = TutorConversation.objects.filter(updated_at__gte=since).count()
    total_cost = sum(e['cost_usd'] for e in endpoints.values())
    return {
        'sampled_rows': len(rows), 'endpoints': endpoints,
        'cost_usd_total': round(total_cost, 4),
        'cost_usd_per_conversation': round(total_cost / sessions, 5) if sessions else None,
        'lessons': {'by_state': states, 'checks_total': checks['total'] or 0,
                    'check_accuracy': round(checks['correct'] / checks['total'], 3) if checks['total'] else None},
        'learning_gain': learning_gain(since),
    }


@api_view(['GET'])
@permission_classes([IsAuthenticated, IsSuperAdmin])
def admin_stats_api(request):
    """Aggregated operational metrics only — no conversation text, no per-student rows."""
    from panel.models import AIUsageLog
    try:
        days = min(365, max(1, int(request.query_params.get('days', 7))))
    except ValueError:
        days = 7
    since = timezone.now() - timedelta(days=days)
    msgs = TutorMessage.objects.filter(created_at__gte=since)
    users = msgs.filter(role='user').values('profile').distinct().count()
    user_msgs = msgs.filter(role='user').count()
    plans = LearningPlan.objects.filter(created_at__gte=since)
    generated = plans.count()
    accepted = plans.filter(accepted_at__isnull=False).count()
    tasks = LearningPlanTask.objects.filter(plan__status='active', plan__accepted_at__gte=since,
                                            scheduled_date__lte=timezone.localdate())
    t_total = tasks.count()
    t_done = tasks.filter(status='completed').count()
    usage = AIUsageLog.objects.filter(endpoint='tutor_chat', created_at__gte=since).aggregate(
        n=Count('id'), failed=Count('id', filter=Q(success=False)),
        latency=Avg('response_time_ms'), tokens=Avg('total_tokens'), total_tokens=Sum('total_tokens'))
    return Response({
        'since': since,
        'quality': _quality_stats(since),
        'engagement': {
            'active_tutor_users': users,
            'messages_per_user': round(user_msgs / users, 1) if users else 0,
            'plans_generated': generated,
            'plans_by_type': dict(plans.values_list('plan_type').annotate(n=Count('id'))),
            'plans_ai_phrased': plans.filter(generated_by='ai').count(),
            'plan_acceptance_rate': round(accepted / generated, 3) if generated else None,
            'task_completion_rate': round(t_done / t_total, 3) if t_total else None,
            'plans_cancelled': plans.filter(status='cancelled').count(),
        },
        'ai': {
            'chat_requests': usage['n'], 'failed': usage['failed'],
            'error_rate': round(usage['failed'] / usage['n'], 3) if usage['n'] else None,
            'avg_latency_ms': round(usage['latency'] or 0),
            'avg_tokens_estimated': round(usage['tokens'] or 0),
            'tokens_estimated_per_active_user': round((usage['total_tokens'] or 0) / users) if users else 0,
        },
        'note': "Engagement (reja/vazifa) o'quv natijasi emas; o'quv natijasini Learner Twin ko'rsatadi.",
    })


# ─── interactive lessons (flag ildizbek_lessons) ────────────────────────────

class LessonsEnabled(BasePermission):
    message = "Interaktiv darslar hozircha yoqilmagan."

    def has_permission(self, request, view):
        from .flags import flag_on
        return flag_on(request.user, 'ildizbek_lessons')


LESSONS = [*TUTOR, LessonsEnabled]


def _lesson_call(fn, *args, **kwargs):
    from .lessons import LessonError
    try:
        return fn(*args, **kwargs), None
    except TutorLesson.DoesNotExist:
        return None, Response({'error': 'Topilmadi'}, status=404)
    except LessonError as exc:
        return None, Response({'error': str(exc)}, status=400)


@api_view(['GET', 'POST'])
@permission_classes(LESSONS)
def lessons_api(request):
    from learning.models import Topic
    from premium.entitlements import ai_quota_allowed
    from tests_app.models import Subject

    from . import lessons
    profile = _profile(request)
    if request.method == 'GET':
        rows = TutorLesson.objects.filter(profile=profile).select_related('topic', 'subject', 'current_question')[:20]
        return Response({'lessons': [lessons.serialize(lesson) for lesson in rows]})
    topic = subject = None
    if request.data.get('topic_id') is not None:
        tid = request.data.get('topic_id')
        topic = Topic.objects.filter(pk=tid).first() if isinstance(tid, int) else None
        if topic is None:
            return Response({'error': 'Mavzu topilmadi'}, status=404)
    slug = request.data.get('subject')
    if isinstance(slug, str) and slug:
        subject = Subject.objects.filter(slug=slug).first()
    subject = subject or (None if topic else profile.target_subject)
    # Pick and validate the topic first: a lesson that cannot start must not use the daily quota.
    topic, err = _lesson_call(lessons.lesson_topic, profile, topic, subject)
    if err:
        return err
    if not ai_quota_allowed(request.user.id, 'lesson', _limits(request, profile)['lessons_per_day']):
        return Response({'error': "Bugungi darslar limiti tugadi. Ertaga davom eting yoki PRO'ga o'ting.",
                         'code': 'lesson_limit'}, status=429)
    lesson, err = _lesson_call(lessons.start_lesson, profile, topic=topic, subject=subject)
    return err or Response(lessons.serialize(lesson), status=201)


@api_view(['GET'])
@permission_classes(LESSONS)
def lesson_detail_api(request, lesson_id):
    from . import lessons
    lesson, err = _lesson_call(lessons.get_lesson, _profile(request), lesson_id)
    return err or Response(lessons.serialize(lesson))


@api_view(['POST'])
@permission_classes(LESSONS)
def lesson_check_api(request, lesson_id):
    from . import lessons
    lesson, err = _lesson_call(lessons.request_check, _profile(request), lesson_id)
    return err or Response(lessons.serialize(lesson))


@api_view(['POST'])
@permission_classes(LESSONS)
def lesson_answer_api(request, lesson_id):
    from . import lessons
    t = request.data.get('time_spent_sec')
    out, err = _lesson_call(lessons.answer, _profile(request), lesson_id, request.data.get('option_id'),
                            time_spent_sec=t if type(t) is int and 0 <= t <= 3600 else None)
    if err:
        return err
    lesson, result = out
    return Response({**lessons.serialize(lesson), 'result': {
        'is_correct': result['is_correct'], 'correct_option_id': result['correct_option_id'],
        'duplicate': result['duplicate']}})


@api_view(['POST'])
@permission_classes(LESSONS)
def lesson_next_api(request, lesson_id):
    from . import lessons
    lesson, err = _lesson_call(lessons.next_part, _profile(request), lesson_id)
    return err or Response(lessons.serialize(lesson))



# ─── image / voice (flag ildizbek_multimodal, paid tiers) ───────────────────

class MultimodalEnabled(BasePermission):
    message = "Rasm va ovoz hozircha yoqilmagan."

    def has_permission(self, request, view):
        from .flags import flag_on
        return flag_on(request.user, 'ildizbek_multimodal')


MULTIMODAL = [*TUTOR, MultimodalEnabled]


def _multimodal_gate(request, profile, available):
    from learning.services import _mentor_rate_limited
    from premium.entitlements import ai_quota_allowed
    limit = _limits(request, profile)['multimodal_per_day']
    if limit <= 0:
        return Response({'error': "Rasm va ovoz PRO tarifida mavjud.", 'code': 'premium_required'}, status=403)
    if not available:
        return Response({'error': "Bu imkoniyat hozir sozlanmagan.", 'code': 'not_configured'}, status=503)
    if _mentor_rate_limited(request.user.id):
        return Response({'error': "Juda ko'p so'rov yubordingiz, biroz kuting."}, status=429)
    if not ai_quota_allowed(request.user.id, 'multimodal', limit):
        return Response({'error': "Bugungi rasm/ovoz limiti tugadi."}, status=429)
    return None


VISION_TASK = ("\n\nRasmdagi masalani o'qi: avval nima so'ralganini qisqa yoz, keyin bosqichma-bosqich tushuntir. "
               "Rasm noaniq bo'lsa yoki o'qiy olmasang, buni ochiq ayt — taxmin qilib to'qima.")


@api_view(['POST'])
@permission_classes(MULTIMODAL)
def chat_image_api(request):
    from core.ai_client import ask_groq
    from tests_app.models import Subject

    from .multimodal import UploadError, image_data_url, vision_model
    profile = _profile(request)
    model = vision_model()
    err = _multimodal_gate(request, profile, model is not None)
    if err:
        return err
    upload = request.FILES.get('image')
    if upload is None:
        return Response({'error': 'Rasm yuborilmadi'}, status=400)
    try:
        data_url = image_data_url(upload)
    except UploadError as exc:
        return Response({'error': str(exc)}, status=400)
    message = str(request.data.get('message') or '').strip()[:chat.MAX_MESSAGE_CHARS] or "Rasmdagi masalani tushuntir"
    slug = request.data.get('subject')
    subject = (Subject.objects.filter(slug=slug).first() if isinstance(slug, str) and slug else None) \
        or profile.target_subject
    conversation = None
    conv_id = request.data.get('conversation')
    if conv_id:
        conversation = TutorConversation.objects.filter(pk=conv_id, profile=profile).first() \
            if str(conv_id).isdigit() else None
        if conversation is None:
            return Response({'error': 'Suhbat topilmadi'}, status=404)
    history = chat.recent_history(profile, conversation=conversation) if conversation else []
    conversation = conversation or chat.start_conversation(profile, f"[Rasm] {message}")
    messages = chat.build_messages(profile, subject, message, '', history)
    messages[-1]['content'] = [{'type': 'text', 'text': message + VISION_TASK},
                               {'type': 'image_url', 'image_url': {'url': data_url}}]
    reply = ask_groq(messages, temperature=0.3, timeout=30.0, model=model, endpoint='tutor_vision')
    reply = reply or "Rasmni hozir tahlil qila olmadim. Masala matnini yozib yuboring — shu zahoti tushuntiraman."
    chat.save_message(profile, 'user', f"[Rasm] {message}", conversation=conversation)
    chat.save_message(profile, 'assistant', reply, conversation=conversation)
    return Response({'conversation': {'id': conversation.id, 'title': conversation.title}, 'reply': reply})


@api_view(['POST'])
@permission_classes(MULTIMODAL)
def transcribe_api(request):
    from core import ai_models
    from core.ai_client import transcribe_audio

    from .multimodal import UploadError, check_audio
    profile = _profile(request)
    err = _multimodal_gate(request, profile, ai_models.task_available('stt'))
    if err:
        return err
    upload = request.FILES.get('audio')
    if upload is None:
        return Response({'error': 'Audio yuborilmadi'}, status=400)
    try:
        ctype = check_audio(upload)
    except UploadError as exc:
        return Response({'error': str(exc)}, status=400)
    text = transcribe_audio(upload.read(), upload.name or 'voice.webm', ctype)
    if not text:
        return Response({'error': "Ovozni matnga aylantirib bo'lmadi. Qaytadan yoki yozib yuboring."}, status=502)
    # The text goes back to the input box: the learner checks it before sending.
    return Response({'text': text[:chat.MAX_MESSAGE_CHARS]})


# ─── exam preparation overview ──────────────────────────────────────────────

@api_view(['GET'])
@permission_classes(TUTOR)
def exam_api(request):
    """Per-subject readiness from real data: diagnostic needed, weak topics, practice links,
    the active exam plan. No score prediction (not validated against real exam results)."""
    from intelligence.diagnostic import needs_diagnostic
    from intelligence.twin import knowledge_map

    from .plans import _subjects
    profile = _profile(request)
    tp = tutor_settings(profile)
    today = timezone.localdate()
    subjects = []
    for subject in _subjects(profile):
        km = knowledge_map(profile, subject, limit=200) or {'items': []}
        measured = [i for i in km['items'] if not i['is_estimate']]
        weak = sorted((i for i in measured if i['mastery'] < 60), key=lambda i: i['mastery'])[:3]
        sid = subject.pk
        steps = []
        if needs_diagnostic(profile, subject):
            steps.append({'kind': 'diagnostic', 'title': 'Fan diagnostikasi', 'href': f'/dashboard/diagnostic?subject_id={sid}',
                          'reason': "Bilim darajangiz hali aniqlanmagan"})
        steps += [{'kind': 'practice', 'title': f"{w['title']}: mashq",
                   'href': f'/sprint?autostart=true&subject={sid}&topic_id={w["topic_id"]}&count=10',
                   'reason': f"O'zlashtirish taxminan {w['mastery']}%"} for w in weak]
        steps.append({'kind': 'timed', 'title': 'Vaqtli test', 'href': '/tests', 'reason': "Imtihon sharoitida mashq"})
        subjects.append({'subject': {'id': sid, 'name': subject.name},
                         'measured_topics': len(measured), 'unsure_topics': len(km['items']) - len(measured),
                         'weak_topics': [{'title': w['title'], 'mastery': w['mastery']} for w in weak],
                         'steps': steps})
    plan = LearningPlan.objects.filter(profile=profile, status='active', plan_type='exam').order_by('-accepted_at').first()
    plan_data = None
    if plan:
        agg = plan.tasks.aggregate(n=Count('id'), done=Count('id', filter=Q(status='completed')))
        plan_data = {'id': plan.id, 'title': plan.title, 'period_end': plan.period_end,
                     'progress': {'completed': agg['done'], 'total': agg['n']}}
    exam_date = tp.exam_date or (plan.period_end if plan else None)
    return Response({
        'exam_target': tp.exam_target, 'exam_date': exam_date,
        'days_left': (exam_date - today).days if exam_date and exam_date >= today else None,
        'subjects': subjects, 'plan': plan_data,
        'prediction': None,
        'note': "Ball bashorati ko'rsatilmaydi: model real imtihon natijalari bilan hali tekshirilmagan.",
    })


class SosEnabled(BasePermission):
    message = "Ildizbek SOS tushuntirishi hozircha yoqilmagan."

    def has_permission(self, request, view):
        from .flags import flag_on
        from .sos import FLAG
        return flag_on(request.user, FLAG)


@api_view(['POST'])
@permission_classes([IsAuthenticated, SosEnabled])
def sos_answer_api(request, post_id):
    """On demand: a voter (or the author after the reveal) asks Ildizbek to explain an SOS
    question. Costs one AI chat use unless the explanation already exists."""
    from learning.models import CommunityPost

    from . import sos
    post = CommunityPost.objects.filter(pk=post_id, post_type='sos_question').first()
    if post is None:
        return Response({'error': 'Post topilmadi'}, status=404)
    if not sos.visible_to(post, request.user):
        return Response({'error': "Avval ovoz bering — keyin Ildizbek tushuntiradi."}, status=403)
    if not (post.poll_data or {}).get('ai_explanation') and not _chat_allowed(request, _profile(request)):
        return Response({'error': "Bugungi AI limitingiz tugadi.", 'code': 'quota'}, status=429)
    try:
        sos.answer(post.pk)
    except sos.SosError as exc:
        return Response({'error': str(exc)}, status=400)
    post.refresh_from_db()
    return Response({'ai_explanation': sos.public_view(post, request.user)})


@api_view(['POST'])
@permission_classes([IsAuthenticated, SosEnabled])
def sos_feedback_api(request, post_id):
    from . import sos
    helpful = request.data.get('helpful')
    if not isinstance(helpful, bool):
        return Response({'error': "helpful true/false bo'lishi kerak"}, status=400)
    try:
        return Response({'ai_explanation': sos.feedback(post_id, request.user, helpful)})
    except sos.SosError as exc:
        return Response({'error': str(exc)}, status=404)
