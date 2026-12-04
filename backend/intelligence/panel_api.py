"""Super Admin panel: review AI topic suggestions and rebuild the Learner Twin."""
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounts.permissions import IsSuperAdmin, IsTeacher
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


@api_view(['GET'])
@permission_classes([IsAuthenticated, IsSuperAdmin])
def intelligence_stats_api(request):
    """Spec A §11 learning metrics in one place (read-only)."""
    from datetime import timedelta

    from django.utils import timezone

    from tests_app.models import RevisionAttempt

    from .models import Experiment, LearnerSkillEvent, LearnerSkillState, Recommendation
    from .models_math import stats
    from .twin import LOW_CONFIDENCE, TWIN_VERSION

    now = timezone.now()
    states = LearnerSkillState.objects.filter(model_version=TWIN_VERSION)
    events = LearnerSkillEvent.objects.filter(model_version=TWIN_VERSION)
    n_states = states.count()

    recs = []
    for row in (Recommendation.objects.values('action_type')
                .annotate(shown=Count('id'), accepted=Count('id', filter=Q(accepted_at__isnull=False)),
                          skipped=Count('id', filter=Q(skipped_at__isnull=False))).order_by('-shown')):
        lo, hi = stats.wilson_interval(row['accepted'], row['shown'])
        recs.append({**row, 'acceptance': round(row['accepted'] / row['shown'], 3) if row['shown'] else None,
                     'ci': [round(lo, 3), round(hi, 3)]})

    # Learning gain proxy: Twin mastery change on topics practised at least twice.
    gains = {}
    for pid, tid, before, after in events.order_by('id').values_list('profile_id', 'topic_id', 'p_before', 'p_after'):
        first, _, n = gains.get((pid, tid), (before, after, 0))
        gains[(pid, tid)] = (first, after, n + 1)
    deltas = [last - first for first, last, n in gains.values() if n >= 2]

    month = RevisionAttempt.objects.filter(answered_at__gte=now - timedelta(days=30))
    revision = {'reviews_30d': month.count(), 'correct_30d': month.filter(is_correct=True).count(),
                'by_box': list(month.values('box_before').annotate(n=Count('id'), correct=Count(
                    'id', filter=Q(is_correct=True))).order_by('box_before'))}

    experiments = []
    for exp in Experiment.objects.all():
        arms = []
        control_n = control_x = 0
        for arm in exp.arms:
            pids = exp.assignments.filter(arm=arm).values_list('profile_id', flat=True)
            qs = RevisionAttempt.objects.filter(profile_id__in=pids, answered_at__gte=exp.started_at or now)
            n, x = qs.count(), qs.filter(is_correct=True).count()
            arm_data = {'arm': arm, 'learners': len(pids), 'reviews': n,
                        'correct_rate': round(x / n, 3) if n else None}
            if arm == exp.arms[0]:
                control_n, control_x = n, x
            elif n >= 10 and control_n >= 10:
                z, p = stats.two_proportion_test(x, n, control_x, control_n)
                h = stats.cohens_h(x / n, control_x / control_n) if n and control_n else 0
                needed = stats.required_n_per_arm(h) if abs(h) > 0.01 else None
                arm_data['significance'] = {
                    'z': round(z, 2), 'p': round(p, 4), 'h': round(h, 3),
                    'needed_per_arm': needed,
                    'powered': len(pids) >= (needed or float('inf')),
                }
            arms.append(arm_data)
        experiments.append({'key': exp.key, 'status': exp.status, 'started_at': exp.started_at, 'arms': arms})

    tagging = [{'subject': s.name, 'tagged': s.tagged, 'total': s.total,
                'auto': TopicSuggestion.objects.filter(question__subject=s, status=TopicSuggestion.ACCEPTED,
                                                       model_name__startswith=topic_suggest.AUTO_PREFIX).count()}
               for s in Subject.objects.annotate(
                   total=Count('questions', filter=Q(questions__is_archived=False), distinct=True),
                   tagged=Count('questions', filter=Q(questions__is_archived=False, questions__topic__isnull=False),
                                distinct=True)).filter(total__gt=0).order_by('-total')]

    from .models import ModelParameterSet
    models = []
    for m in ModelParameterSet.objects.order_by('name'):
        metrics = m.metrics or {}
        test = metrics.get('test') or {k: metrics[k] for k in ('baseline', 'bkt', 'pfa', 'pfa_irt',
                                                                 'dina_topic_qmatrix', 'rasch', '2pl') if k in metrics}
        models.append({'name': m.name, 'version': m.version, 'trained_at': m.trained_at, 'metrics': test})

    # Item quality from last calibration run
    iq = ModelParameterSet.objects.filter(name='item_quality').order_by('-created_at').first()
    irt_params = ModelParameterSet.objects.filter(name='irt').order_by('-created_at').first()
    item_quality = None
    if iq and iq.metrics:
        m = iq.metrics
        item_quality = {
            'trained_at': iq.trained_at,
            'items_analyzed': m.get('items_analyzed', 0),
            'responses': m.get('responses', 0),
            'misfit_count': m.get('misfit_count', 0),
            'misfit_items': m.get('misfit_items', [])[:10],
            'low_discrimination_count': m.get('low_discrimination_count', 0),
            'low_discrimination_items': m.get('low_discrimination_items', [])[:10],
            'difficulty_range': m.get('difficulty_range'),
        }
    calibration_freshness = None
    if irt_params:
        age_days = (now - irt_params.trained_at).days if irt_params.trained_at else None
        calibration_freshness = {
            'last_calibrated': irt_params.trained_at,
            'age_days': age_days,
            'stale': age_days is None or age_days > 14,
            'version': irt_params.version,
        }

    # Twin health: stale learners and event rate trend
    stale_cutoff = now - timedelta(days=30)
    stale_learners = 0
    if n_states:
        active_profiles = set(states.filter(last_practiced_at__gte=stale_cutoff).values_list('profile', flat=True))
        all_profiles = set(states.values_list('profile', flat=True).distinct())
        stale_learners = len(all_profiles - active_profiles)
    events_7d = dict(events.filter(created_at__gte=now - timedelta(days=7)).values_list('source').annotate(n=Count('id')))
    events_prev_7d = dict(events.filter(
        created_at__gte=now - timedelta(days=14), created_at__lt=now - timedelta(days=7),
    ).values_list('source').annotate(n=Count('id')))

    # Monitor baseline
    monitor = ModelParameterSet.objects.filter(name='monitor_baseline').order_by('-created_at').first()
    monitor_health = None
    if monitor and monitor.metrics:
        monitor_health = {
            'last_check': monitor.trained_at,
            'auc': monitor.metrics.get('auc'),
            'log_loss': monitor.metrics.get('log_loss'),
            'ece': monitor.metrics.get('ece'),
            'n': monitor.metrics.get('n'),
        }

    # Recommendation effectiveness (Phase 3): mastery delta after accepted recommendations
    accepted_recs = Recommendation.objects.filter(accepted_at__isnull=False).select_related('target_topic')
    effectiveness = {}
    for rec in accepted_recs:
        if rec.target_topic_id is None:
            continue
        post_events = events.filter(
            profile_id=rec.profile_id, topic_id=rec.target_topic_id,
            created_at__gte=rec.accepted_at, created_at__lte=rec.accepted_at + timedelta(hours=24),
        ).order_by('created_at')
        if not post_events.exists():
            continue
        first_p = post_events.first().p_before
        last_p = post_events.last().p_after
        delta = last_p - first_p
        atype = rec.action_type
        if atype not in effectiveness:
            effectiveness[atype] = {'deltas': [], 'count': 0}
        effectiveness[atype]['deltas'].append(delta)
        effectiveness[atype]['count'] += 1

    rec_effectiveness = []
    for atype, data in effectiveness.items():
        d = data['deltas']
        rec_effectiveness.append({
            'action_type': atype,
            'accepted_with_outcome': data['count'],
            'mean_delta': round(sum(d) / len(d), 4) if d else None,
            'positive_rate': round(sum(1 for x in d if x > 0) / len(d), 3) if d else None,
        })

    # Item exposure (Phase 2)
    from datetime import date
    from .models import ItemExposure
    today = date.today()
    week_ago = today - timedelta(days=7)
    exposure_7d = ItemExposure.objects.filter(window_start__gte=week_ago)
    total_exposures = sum(e.count for e in exposure_7d)
    unique_items_exposed = exposure_7d.values('question').distinct().count()

    # Phase 4: risk model + segmentation
    risk_model_data = ModelParameterSet.objects.filter(name='risk_model').order_by('-created_at').first()
    risk_summary = None
    if risk_model_data and risk_model_data.metrics:
        rm = risk_model_data.metrics
        risk_summary = {
            'trained_at': risk_model_data.trained_at,
            'auc': rm.get('full', {}).get('auc'),
            'avg_cv_auc': rm.get('avg_cv_auc'),
            'n': rm.get('full', {}).get('n'),
            'positives': rm.get('full', {}).get('positives'),
        }

    # Phase 5: evidence gates for advanced models
    from django.core.cache import cache as django_cache
    from .advanced_models import check_evidence_gates
    cache_key = 'intelligence:evidence_gates'
    evidence_gates = django_cache.get(cache_key)
    if evidence_gates is None:
        evidence_gates = check_evidence_gates()
        django_cache.set(cache_key, evidence_gates, 300)

    segments_data = ModelParameterSet.objects.filter(name='learner_segments').order_by('-created_at').first()
    segments_summary = None
    if segments_data and segments_data.metrics:
        segments_summary = {
            'trained_at': segments_data.trained_at,
            'k': segments_data.metrics.get('k'),
            'silhouette': segments_data.metrics.get('silhouette'),
            'segments': segments_data.metrics.get('segments', []),
        }

    return Response({
        'twin': {'learners': states.values('profile').distinct().count(), 'states': n_states,
                 'estimate_share': round(states.filter(confidence__lt=LOW_CONFIDENCE).count() / n_states, 3)
                 if n_states else None,
                 'events_7d': events_7d,
                 'events_prev_7d': events_prev_7d,
                 'stale_learners_30d': stale_learners,
                 'monitor': monitor_health},
        'recommendations': recs,
        'learning_gain': {'topics': len(deltas),
                          'mean_delta': round(sum(deltas) / len(deltas), 4) if deltas else None},
        'revision': revision,
        'experiments': experiments,
        'tagging': tagging,
        'models': models,
        'item_quality': item_quality,
        'calibration': calibration_freshness,
        'item_exposure': {
            'total_7d': total_exposures,
            'unique_items_7d': unique_items_exposed,
        },
        'rec_effectiveness': rec_effectiveness,
        'risk_model': risk_summary,
        'segments': segments_summary,
        'evidence_gates': {
            k: {'ready': v['ready'], **{kk: vv for kk, vv in v.items() if kk not in ('details', 'ready')}}
            for k, v in evidence_gates.items()
        },
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated, IsTeacher])
def teacher_at_risk_api(request):
    """Teacher dashboard: at-risk students with risk factors (Phase 4).
    Behind predictive_intelligence feature flag. NEVER shows risk to students."""
    from premium.entitlements import flag_enabled
    if not flag_enabled('predictive_intelligence'):
        return Response({'enabled': False, 'students': []})

    from teacher.models import TeacherStudent
    teacher_profile = request.user.profile
    student_pids = TeacherStudent.objects.filter(
        teacher=teacher_profile).values_list('student_id', flat=True)
    if not student_pids:
        return Response({'enabled': True, 'students': []})

    from .models import ModelParameterSet
    from .prediction import FEATURE_NAMES, predict_risk
    model = ModelParameterSet.objects.filter(name='risk_model').order_by('-created_at').first()
    if not model or not model.params:
        return Response({'enabled': True, 'students': [], 'model_missing': True})

    p = model.params
    w, b, means, stds = p['weights'], p['bias'], p['means'], p['stds']

    from accounts.models import Profile
    from .prediction import extract_features

    students = []
    for profile in Profile.objects.filter(id__in=student_pids).select_related('user'):
        feat = extract_features(profile)
        if feat is None:
            continue
        risk = predict_risk(feat, w, b, means, stds)
        factors = []
        if feat['gap_days'] > 7:
            factors.append(f"{feat['gap_days']} kun faoliyatsiz")
        if feat['days_active_7'] < 2:
            factors.append("Haftalik faollik past")
        if feat['mastery_trend'] < -0.01:
            factors.append("O'zlashtirish pasaymoqda")
        if feat['revision_compliance'] < 0.3:
            factors.append("Takrorlash past")
        students.append({
            'profile_id': profile.id,
            'username': profile.user.username,
            'risk_score': round(risk, 3),
            'risk_level': 'high' if risk > 0.7 else 'medium' if risk > 0.4 else 'low',
            'factors': factors,
            'days_active_30': feat['days_active_30'],
            'gap_days': feat['gap_days'],
            'mastery_avg': round(feat['mastery_avg'], 3),
        })
    students.sort(key=lambda s: s['risk_score'], reverse=True)
    return Response({'enabled': True, 'students': students})
