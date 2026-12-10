"""Observation adapter: graded answers -> uniform evidence for the Twin.

Reads existing answer tables only; no answer data is copied. Rules
(docs/intelligence/IMPLEMENTATION_STATUS.md decisions):
  * Sources: tests (AttemptAnswer of completed attempts), Sprint/Blitz/Loop-Sprint first
    answers (QuizSessionAnswer), revision reviews (RevisionAttempt).
  * Arena is excluded in v1 (incl. the Loop's ghost-arena mode). Sprint "revenge" retries
    are not separate rows and are not evidence (immediate repeat of the same item).
  * Questions without a topic carry no skill evidence.
  * AI-graded types (open_written, writing_task) are excluded: AI must not move mastery.
  * Skipped answers are not evidence.
Canonical order for rebuilds: (observed_at, source, source_id).
"""
from dataclasses import dataclass
from datetime import datetime

from sprint.models import QuizSession, QuizSessionAnswer
from tests_app.models import AttemptAnswer, RevisionAttempt

SOURCE_TEST = 'test'
SOURCE_SPRINT = 'sprint'
SOURCE_REVISION = 'revision'
AI_GRADED_TYPES = ('open_written', 'writing_task')
# Tutor lesson checks are bank questions graded by the server, same evidence as Sprint.
SPRINT_MODES = (QuizSession.MODE_SPRINT, QuizSession.MODE_BLITZ, QuizSession.MODE_LOOP_SPRINT,
                QuizSession.MODE_TUTOR_CHECK)


@dataclass(frozen=True)
class Observation:
    profile_id: int
    topic_id: int
    question_id: int
    source: str
    source_id: int
    correct: bool
    weight: float
    observed_at: datetime


def _require(ids, profile_id):
    if ids is None and profile_id is None:
        raise ValueError('ids or profile_id is required')


def _tagged(qs, prefix='question__'):
    return (qs.filter(**{f'{prefix}topic__isnull': False})
            .exclude(**{f'{prefix}question_type__in': AI_GRADED_TYPES}))


def test_observations(attempt_id=None, profile_id=None):
    """Observations from completed test attempts, filtered by attempt or by profile."""
    _require(attempt_id, profile_id)
    qs = (_tagged(AttemptAnswer.objects.filter(attempt__is_completed=True))
          .select_related('attempt', 'question')
          .order_by('attempt__completed_at', 'attempt_id', 'id'))
    if attempt_id is not None:
        qs = qs.filter(attempt_id=attempt_id)
    if profile_id is not None:
        qs = qs.filter(attempt__profile_id=profile_id)
    return [Observation(
        profile_id=a.attempt.profile_id, topic_id=a.question.topic_id, question_id=a.question_id,
        source=SOURCE_TEST, source_id=a.id, correct=bool(a.is_correct), weight=1.0,
        observed_at=a.answered_at or a.attempt.completed_at,
    ) for a in qs if not a.is_skipped]


def sprint_observations(ids=None, profile_id=None):
    """First answers in Sprint / Blitz / Loop-Sprint sessions."""
    _require(ids, profile_id)
    qs = (_tagged(QuizSessionAnswer.objects.filter(session__mode__in=SPRINT_MODES))
          .values('id', 'question_id', 'question__topic_id', 'is_correct', 'answered_at',
                  'session__user__profile__id')
          .order_by('answered_at', 'id'))
    if ids is not None:
        qs = qs.filter(id__in=ids)
    if profile_id is not None:
        qs = qs.filter(session__user__profile__id=profile_id)
    return [Observation(
        profile_id=r['session__user__profile__id'], topic_id=r['question__topic_id'],
        question_id=r['question_id'], source=SOURCE_SPRINT, source_id=r['id'],
        correct=r['is_correct'], weight=1.0, observed_at=r['answered_at'],
    ) for r in qs]


def revision_observations(ids=None, profile_id=None):
    """Graded revision reviews. Limit: the item is the same question answered wrong
    before, so part of a correct review can be recall of that answer (spec A §8.4)."""
    _require(ids, profile_id)
    qs = (_tagged(RevisionAttempt.objects.all())
          .values('id', 'profile_id', 'question_id', 'question__topic_id', 'is_correct', 'answered_at')
          .order_by('answered_at', 'id'))
    if ids is not None:
        qs = qs.filter(id__in=ids)
    if profile_id is not None:
        qs = qs.filter(profile_id=profile_id)
    return [Observation(
        profile_id=r['profile_id'], topic_id=r['question__topic_id'], question_id=r['question_id'],
        source=SOURCE_REVISION, source_id=r['id'], correct=r['is_correct'], weight=1.0,
        observed_at=r['answered_at'],
    ) for r in qs]


SOURCES = {SOURCE_SPRINT: sprint_observations, SOURCE_REVISION: revision_observations}


def all_observations(profile_id):
    """Every source for one learner, in canonical order."""
    obs = (test_observations(profile_id=profile_id)
           + sprint_observations(profile_id=profile_id)
           + revision_observations(profile_id=profile_id))
    return sorted(obs, key=lambda o: (o.observed_at, o.source, o.source_id))
