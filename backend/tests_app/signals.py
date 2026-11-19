import logging
from django.db import transaction
from django.db.models.signals import post_save, m2m_changed
from django.dispatch import receiver

from core import background
from tests_app.models import TestSet
from tests_app.notifications import send_new_test_notifications

logger = logging.getLogger(__name__)


@receiver(post_save, sender=TestSet)
def on_test_set_saved(sender, instance, created, **kwargs):
    """When a test is created or updated with is_published=True."""
    if (
        instance.is_published
        and not instance.is_random
        and not instance.is_archived
        and not instance.is_live_mock
        and instance.notified_at is None
    ):
        # Agar savollar hali bo'lmasa (masalan test endi yaratildi), m2m_changed signali orqali yuboriladi
        if instance.questions.exists():
            test_id = instance.id
            # Fire once transaction commits so that any atomic block is completed
            transaction.on_commit(lambda: background.submit(send_new_test_notifications, test_id))


@receiver(m2m_changed, sender=TestSet.questions.through)
def on_test_set_questions_changed(sender, instance, action, **kwargs):
    """When questions are attached to a TestSet that is already published."""
    if (
        action == 'post_add'
        and instance.is_published
        and not instance.is_random
        and not instance.is_archived
        and not instance.is_live_mock
        and instance.notified_at is None
    ):
        test_id = instance.id
        transaction.on_commit(lambda: background.submit(send_new_test_notifications, test_id))


# --- answer history: a TestSet with attempts is never deleted -------------------------
from django.db.models import ProtectedError as _ProtectedError  # noqa: E402
from django.db.models.signals import pre_delete as _pre_delete  # noqa: E402


@receiver(_pre_delete, sender=TestSet, dispatch_uid='protect_testset_attempts')
def protect_testset_with_attempts(sender, instance, **kwargs):
    """Deleting a TestSet would cascade to its attempts and answers. Every UI path archives
    such a test instead; this guard stops any remaining path (shell, scripts, queryset
    deletes) from silently wiping students' history."""
    attempts = instance.attempts.all()
    if attempts.exists():
        raise _ProtectedError(
            f"TestSet {instance.pk} has attempts; archive it instead of deleting it.",
            set(attempts[:10]),
        )


# --- M4: keep the option a student chose, whatever happens to it later ----------------
from django.db.models.signals import pre_delete as _m4_pre_delete  # noqa: E402
from django.db.models.signals import pre_save as _m4_pre_save  # noqa: E402

from . import selection as _selection  # noqa: E402
from .models import AnswerOption as _AnswerOption  # noqa: E402
from .models import AttemptAnswer as _M4AttemptAnswer  # noqa: E402
from .models import GroupOption as _GroupOption  # noqa: E402


@receiver(_m4_pre_save, sender=_M4AttemptAnswer, dispatch_uid='m4_answer_selection_snapshot')
def snapshot_answer_selection(sender, instance, **kwargs):
    """Copy the chosen option onto the answer the first time it is saved with it."""
    snap = instance.selection_snapshot
    current = instance.selected_choice_id or instance.grouped_option_id
    if not current:
        return  # nothing chosen, or the option was deleted later: keep what we have
    if snap and snap.get('option_id') == current:
        return  # already recorded; snapshots are never rewritten
    instance.selection_snapshot = _selection.snapshot_for_answer(instance)


def _option_changed(instance, fields):
    if instance._state.adding or not instance.pk:
        return False
    old = type(instance).objects.filter(pk=instance.pk).values(*fields).first()
    return old is not None and any(old[f] != getattr(instance, f) for f in fields)


@receiver(_m4_pre_save, sender=_AnswerOption, dispatch_uid='m4_choice_before_change')
def snapshot_before_choice_change(sender, instance, **kwargs):
    if _option_changed(instance, ('text', 'is_correct')):
        _selection.fill_missing_for_choice(instance)


@receiver(_m4_pre_delete, sender=_AnswerOption, dispatch_uid='m4_choice_before_delete')
def snapshot_before_choice_delete(sender, instance, **kwargs):
    _selection.fill_missing_for_choice(instance)


@receiver(_m4_pre_save, sender=_GroupOption, dispatch_uid='m4_group_option_before_change')
def snapshot_before_group_option_change(sender, instance, **kwargs):
    if _option_changed(instance, ('text', 'label')):
        _selection.fill_missing_for_group_option(instance)


@receiver(_m4_pre_delete, sender=_GroupOption, dispatch_uid='m4_group_option_before_delete')
def snapshot_before_group_option_delete(sender, instance, **kwargs):
    _selection.fill_missing_for_group_option(instance)
