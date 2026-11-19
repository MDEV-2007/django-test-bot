"""Question / test content versions (G4).

A question's version changes only when its *content* changes: body, type, options and
their correctness, matching pairs, accepted answers, sub-questions, grouped-item key or
reference answer. Every answer records the version it was graded against
(`AttemptAnswer.question_version`), and every attempt the version of its test
(`Attempt.assessment_version`), so statistics never mix an edited question with its
earlier wording or key.

Call `refresh_question_version(question)` at the end of every flow that edits a question
and its children (teacher editor, panel answer-key review, Django admin).

Concurrency: an edit flow takes `lock_question(question)` inside its transaction *before*
it changes anything. Two people editing the same question then run one after the other,
each edit is hashed on its own and gets its own version and QuestionRevision row
(1 -> 2 -> 3). Without the lock both could read version 1, both write version 2, and one
content state would never get a revision.
"""
import hashlib
import json

from django.db import transaction
from django.db.models import F


def fingerprint(question):
    """Stable hash of everything that defines what a student sees and how it is graded."""
    payload = {
        'type': question.question_type,
        'body': (question.body or '').strip(),
        'reference_answer': (getattr(question, 'reference_answer', '') or '').strip(),
        'options': [
            [(c.text or '').strip(), bool(c.is_correct)]
            for c in question.choices.order_by('id')
        ],
        'pairs': [
            [p.left_key, (p.left_text or '').strip(), p.right_key, (p.right_text or '').strip()]
            for p in question.matching_pairs.order_by('order', 'id')
        ],
        'accepted': [(a.text or '').strip() for a in question.accepted_answers.order_by('order', 'id')],
        'sub_questions': [
            [s.label, (s.text or '').strip(), (s.reference_answer or '').strip()]
            for s in question.sub_questions.order_by('order', 'id')
        ],
        'group_key': question.correct_group_option_id,
        'group_options': [
            [o.label, (o.text or '').strip()]
            for o in (question.group.options.order_by('order', 'id') if question.group_id else [])
        ],
        # What the student sees besides text, and how much the answer weighs.
        'image': question.image_url or (question.image.name if question.image else ''),
        'audio': getattr(question, 'audio_url', '') or '',
        'points': question.points,
    }
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def snapshot(question):
    """Full content of one version, kept inside IlmIldizi (never exported).

    Covers everything `fingerprint` hashes, with option ids and positions, so any
    version's options can be shown exactly as students saw them (M4: per-answer
    `AttemptAnswer.selection_snapshot` records which one each student chose)."""
    group = question.group if question.group_id else None
    return {
        'type': question.question_type,
        'body': question.body,
        'reference_answer': getattr(question, 'reference_answer', '') or '',
        'options': [
            {'id': c.id, 'index': i, 'text': c.text, 'is_correct': c.is_correct}
            for i, c in enumerate(question.choices.order_by('id'))
        ],
        'pairs': [
            {'left_key': p.left_key, 'left_text': p.left_text,
             'right_key': p.right_key, 'right_text': p.right_text}
            for p in question.matching_pairs.order_by('order', 'id')
        ],
        'accepted': [a.text for a in question.accepted_answers.order_by('order', 'id')],
        'sub_questions': [
            {'label': s.label, 'text': s.text, 'reference_answer': s.reference_answer}
            for s in question.sub_questions.order_by('order', 'id')
        ],
        'group_options': [
            {'id': o.id, 'label': o.label, 'text': o.text}
            for o in (group.options.order_by('order', 'id') if group else [])
        ],
        'correct_group_option_id': question.correct_group_option_id,
        'image': question.image_url or (question.image.name if question.image else ''),
        'audio': getattr(question, 'audio_url', '') or '',
        'points': question.points,
    }


def lock_question(question):
    """Row-lock `question` until the surrounding transaction ends and reload it.

    Must be called inside transaction.atomic(); a no-op lock on SQLite (one writer)."""
    from .models import Question

    Question.objects.select_for_update().filter(pk=question.pk).values_list('pk', flat=True).first()
    question.refresh_from_db()
    return question


@transaction.atomic
def refresh_question_version(question):
    """Re-hash a question after an edit; bump its version (and its tests') on change.

    Returns True when a new version was created. A question that was never hashed yet
    (created by an import) is bumped only if students already answered it, because
    its earlier content is unknown.
    """
    from .models import AttemptAnswer, QuestionRevision, TestSet

    # Hash what is stored, not a possibly stale in-memory instance, and hold the row so
    # two refreshes of the same question can't both take the same next version.
    lock_question(question)
    current = fingerprint(question)
    if current == question.content_hash:
        return False
    answered = AttemptAnswer.objects.filter(question=question).exists()
    bump = bool(question.content_hash) or answered
    if bump:
        question.content_version += 1
    question.content_hash = current
    question.save(update_fields=['content_version', 'content_hash'])
    if bump:
        # A new version number is only ever taken under the row lock: create, never overwrite.
        QuestionRevision.objects.create(
            question=question, version=question.content_version,
            content_hash=current, snapshot=snapshot(question),
        )
    else:  # first hash of an unanswered question: record its current version
        QuestionRevision.objects.update_or_create(
            question=question,
            version=question.content_version,
            defaults={'content_hash': current, 'snapshot': snapshot(question)},
        )
    if bump:
        TestSet.objects.filter(questions=question).update(content_version=F('content_version') + 1)
    return bump


def stamp_question_versions(attempt):
    """Record the current question versions on answers created in bulk (attempt start)."""
    from django.db.models import OuterRef, Subquery

    from .models import AttemptAnswer, Question

    AttemptAnswer.objects.filter(attempt=attempt, question_version__isnull=True).update(
        question_version=Subquery(
            Question.objects.filter(pk=OuterRef('question_id')).values('content_version')[:1]
        )
    )


def graded_revision(answer):
    """Content snapshot of the version this answer was graded against, when the question
    changed since; None when the answer predates versioning or nothing changed."""
    from .models import QuestionRevision

    version = answer.question_version
    if not version or version == answer.question.content_version:
        return None
    revision = (
        QuestionRevision.objects.filter(question_id=answer.question_id, version=version)
        .values_list('snapshot', flat=True).first()
    )
    return revision or None
