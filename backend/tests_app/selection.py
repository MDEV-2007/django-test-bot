"""Immutable snapshots of the option a student chose (integration audit M4).

AttemptAnswer.selected_choice / grouped_option point at live option rows. Editing a
question can change an option's text, correctness or position, or delete it (the FK is
then set to NULL). The answer's grade (is_correct) was always kept; the snapshot keeps
*which* option it was and what it said:

    {"kind": "choice", "option_id": 12, "text": "1336", "is_correct": true, "index": 0,
     "label": "A", "taken": "answer"}
    {"kind": "group_option", "option_id": 7, "text": "Rest", "label": "K",
     "is_correct": false, "taken": "answer"}

`taken` says when the copy was made: "answer" (when the student answered, exact),
"before_change" (just before the option was edited or deleted) or "backfill" (from the
option's state when the backfill ran, for answers older than this feature).

A snapshot is written once and never changed. It is filled:
- when an answer with a selection is saved (pre_save);
- for every answer still without one, just before its option is edited (text,
  correctness) or deleted - through any path, including queryset deletes (pre_save /
  pre_delete on AnswerOption and GroupOption);
- by `manage.py backfill_answer_snapshots` for older answers.
"""


def _choice_snapshot(option, taken):
    ids = list(
        type(option).objects.filter(question_id=option.question_id)
        .order_by('id').values_list('id', flat=True)
    )
    index = ids.index(option.id) if option.id in ids else None
    return {
        'kind': 'choice', 'option_id': option.id, 'text': option.text,
        'is_correct': bool(option.is_correct), 'index': index,
        'label': chr(65 + index) if index is not None and index < 26 else None,
        'taken': taken,
    }


def _group_snapshot(option, correct_option_id, taken):
    return {
        'kind': 'group_option', 'option_id': option.id, 'text': option.text,
        'label': option.label, 'is_correct': option.id == correct_option_id, 'taken': taken,
    }


def snapshot_for_answer(answer, taken='answer'):
    """Snapshot of the answer's current selection, or None when nothing is selected."""
    if answer.selected_choice_id:
        return _choice_snapshot(answer.selected_choice, taken)
    if answer.grouped_option_id:
        question = answer.question
        return _group_snapshot(answer.grouped_option, question.correct_group_option_id, taken)
    return None


def fill_missing_for_choice(option, taken='before_change'):
    """Snapshot `option` (as it is now in the database) onto answers that chose it and have
    no snapshot yet. Returns the number of answers filled."""
    from .models import AnswerOption, AttemptAnswer

    stored = AnswerOption.objects.filter(pk=option.pk).first()
    if stored is None:
        return 0
    return AttemptAnswer.objects.filter(
        selected_choice_id=option.pk, selection_snapshot__isnull=True,
    ).update(selection_snapshot=_choice_snapshot(stored, taken))


def fill_missing_for_group_option(option, taken='before_change'):
    from .models import AttemptAnswer, GroupOption

    stored = GroupOption.objects.filter(pk=option.pk).first()
    if stored is None:
        return 0
    filled = 0
    pending = AttemptAnswer.objects.filter(
        grouped_option_id=option.pk, selection_snapshot__isnull=True,
    ).select_related('question')
    by_question = {}
    for answer in pending:
        by_question.setdefault(answer.question.correct_group_option_id, []).append(answer.pk)
    for correct_id, ids in by_question.items():
        filled += AttemptAnswer.objects.filter(pk__in=ids).update(
            selection_snapshot=_group_snapshot(stored, correct_id, taken)
        )
    return filled
