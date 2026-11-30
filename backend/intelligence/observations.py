"""Observation adapter: graded answers -> uniform evidence for the Twin.

Reads existing answer tables only; no answer data is copied. v1 sources and rules
(docs/intelligence/IMPLEMENTATION_STATUS.md decisions):
  * Tests (AttemptAnswer of completed attempts) only; Sprint/Revision come in step 5,
    Arena is excluded in v1.
  * Questions without a topic carry no skill evidence.
  * AI-graded types (open_written, writing_task) are excluded: AI must not move mastery.
  * Skipped answers are not evidence.
Order is (attempt.completed_at, attempt id, answer id) for both live updates and rebuilds.
"""
from dataclasses import dataclass
from datetime import datetime

from tests_app.models import AttemptAnswer

SOURCE_TEST = 'test'
AI_GRADED_TYPES = ('open_written', 'writing_task')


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


def test_observations(attempt_id=None, profile_id=None):
    """Observations from completed test attempts, filtered by attempt or by profile."""
    if attempt_id is None and profile_id is None:
        raise ValueError('attempt_id or profile_id is required')
    qs = (AttemptAnswer.objects
          .filter(attempt__is_completed=True, question__topic__isnull=False)
          .exclude(question__question_type__in=AI_GRADED_TYPES)
          .select_related('attempt', 'question')
          .order_by('attempt__completed_at', 'attempt_id', 'id'))
    if attempt_id is not None:
        qs = qs.filter(attempt_id=attempt_id)
    if profile_id is not None:
        qs = qs.filter(attempt__profile_id=profile_id)
    out = []
    for ans in qs:
        if ans.is_skipped:
            continue
        out.append(Observation(
            profile_id=ans.attempt.profile_id,
            topic_id=ans.question.topic_id,
            question_id=ans.question_id,
            source=SOURCE_TEST,
            source_id=ans.id,
            correct=bool(ans.is_correct),
            weight=1.0,
            observed_at=ans.answered_at or ans.attempt.completed_at,
        ))
    return out
