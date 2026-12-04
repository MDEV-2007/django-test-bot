"""Phase 5: Advanced model evidence gates and production pipeline.

Each component (CDM, DKT, 3PL) has an evidence gate that must be met
before it can be promoted to production use.
"""
from django.db.models import Count
from django.utils import timezone

from intelligence.models import LearnerSkillEvent, ModelParameterSet
from intelligence.models_math import evaluation
from intelligence.twin import TWIN_VERSION


def check_evidence_gates():
    """Check all Phase 5 evidence gates. Returns dict of component -> status."""
    return {
        'cdm': _check_cdm_gate(),
        'dkt': _check_dkt_gate(),
        '3pl': _check_3pl_gate(),
    }


def _check_cdm_gate():
    """CDM gate: expert-validated Q-matrix for at least 1 subject."""
    qmatrix = ModelParameterSet.objects.filter(name='q_matrix').first()
    cdm_benchmark = ModelParameterSet.objects.filter(name='cdm_benchmark').first()
    has_qmatrix = bool(qmatrix and qmatrix.params.get('matrix'))
    beats_bkt = False
    if cdm_benchmark and cdm_benchmark.metrics:
        cdm_ll = cdm_benchmark.metrics.get('cdm', {}).get('log_loss', 999)
        bkt_ll = cdm_benchmark.metrics.get('bkt', {}).get('log_loss', 999)
        beats_bkt = cdm_ll < bkt_ll
    return {
        'ready': has_qmatrix and beats_bkt,
        'has_qmatrix': has_qmatrix,
        'beats_bkt': beats_bkt,
        'details': cdm_benchmark.metrics if cdm_benchmark else None,
    }


def _check_dkt_gate():
    """DKT gate: 100K+ observations and DKT beats BKT on held-out log-loss."""
    n_obs = LearnerSkillEvent.objects.filter(model_version=TWIN_VERSION).count()
    dkt_benchmark = ModelParameterSet.objects.filter(name='dkt_benchmark').first()
    beats_bkt = False
    if dkt_benchmark and dkt_benchmark.metrics:
        beats_bkt = dkt_benchmark.metrics.get('dkt_wins', False)
    return {
        'ready': n_obs >= 100_000 and beats_bkt,
        'observations': n_obs,
        'threshold': 100_000,
        'beats_bkt': beats_bkt,
        'details': dkt_benchmark.metrics if dkt_benchmark else None,
    }


def _check_3pl_gate():
    """3PL gate: 500+ responses per item for target items; c improves fit."""
    from tests_app.models import Question
    from sprint.models import QuizSessionAnswer

    items_with_500 = (QuizSessionAnswer.objects
                      .values('question')
                      .annotate(n=Count('id'))
                      .filter(n__gte=500)
                      .count())
    benchmark_3pl = ModelParameterSet.objects.filter(name='3pl_benchmark').first()
    improves_fit = False
    if benchmark_3pl and benchmark_3pl.metrics:
        ll_2pl = benchmark_3pl.metrics.get('2pl', {}).get('log_loss', 999)
        ll_3pl = benchmark_3pl.metrics.get('3pl', {}).get('log_loss', 999)
        improves_fit = ll_3pl < ll_2pl
    return {
        'ready': items_with_500 >= 10 and improves_fit,
        'items_with_500_responses': items_with_500,
        'threshold': 10,
        'improves_fit': improves_fit,
        'details': benchmark_3pl.metrics if benchmark_3pl else None,
    }


def build_cdm_production(subject, q_matrix_params):
    """Run CDM (DINA) on a subject with validated Q-matrix.
    Returns per-learner skill mastery posteriors."""
    from intelligence.models_math.cdm import fit_em, posterior
    from intelligence.models import LearnerSkillState

    q_matrix = q_matrix_params['matrix']
    skill_names = q_matrix_params.get('skill_names', [])

    states = LearnerSkillState.objects.filter(
        model_version=TWIN_VERSION,
        topic__subject=subject,
    ).select_related('profile', 'topic')

    profiles = {}
    for s in states:
        pid = s.profile_id
        if pid not in profiles:
            profiles[pid] = {}
        profiles[pid][str(s.topic_id)] = {
            'p_mastery': s.p_mastery,
            'correct': s.correct,
            'attempts': s.attempts,
        }

    learner_data = []
    profile_ids = []
    for pid, topic_states in profiles.items():
        responses = {}
        for item_id in q_matrix:
            if item_id in topic_states:
                ts = topic_states[item_id]
                responses[item_id] = 1 if ts['p_mastery'] > 0.5 else 0
        if responses:
            learner_data.append(responses)
            profile_ids.append(pid)

    if not learner_data:
        return None

    slip, guess = fit_em(learner_data, q_matrix)

    results = []
    for i, responses in enumerate(learner_data):
        marginals, _ = posterior(responses, q_matrix, slip, guess)
        results.append({
            'profile_id': profile_ids[i],
            'skill_mastery': dict(zip(skill_names, [round(m, 3) for m in marginals])),
        })

    return {
        'results': results,
        'slip': {k: round(v, 3) for k, v in slip.items()},
        'guess': {k: round(v, 3) for k, v in guess.items()},
        'n_learners': len(results),
        'skill_names': skill_names,
    }
