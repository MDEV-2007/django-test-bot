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


# --- G4 content versions (tests_app.versioning) ---------------------------------------
from django.db.models import F as _F  # noqa: E402
from django.db.models.signals import m2m_changed as _m2m_changed  # noqa: E402
from django.db.models.signals import pre_save as _pre_save  # noqa: E402
from django.dispatch import receiver as _receiver  # noqa: E402

from .models import Attempt as _Attempt  # noqa: E402
from .models import AttemptAnswer as _AttemptAnswer  # noqa: E402
from .models import Question as _Question  # noqa: E402
from .models import TestSet as _TestSet  # noqa: E402


@_receiver(_pre_save, sender=_Attempt, dispatch_uid='g4_attempt_assessment_version')
def stamp_assessment_version(sender, instance, **kwargs):
    if instance._state.adding and instance.assessment_version is None and instance.test_id:
        instance.assessment_version = (
            _TestSet.objects.filter(pk=instance.test_id).values_list('content_version', flat=True).first()
        )


@_receiver(_pre_save, sender=_AttemptAnswer, dispatch_uid='g4_answer_question_version')
def stamp_question_version(sender, instance, **kwargs):
    if instance.question_version is None and instance.question_id:
        instance.question_version = (
            _Question.objects.filter(pk=instance.question_id).values_list('content_version', flat=True).first()
        )


@_receiver(_m2m_changed, sender=_TestSet.questions.through, dispatch_uid='g4_testset_membership')
def bump_test_version_on_membership(sender, instance, action, reverse, pk_set, **kwargs):
    if action not in ('post_add', 'post_remove', 'post_clear'):
        return
    if reverse:  # question.test_sets.add(...): instance is the question
        _TestSet.objects.filter(pk__in=pk_set or []).update(content_version=_F('content_version') + 1)
    else:
        _TestSet.objects.filter(pk=instance.pk).update(content_version=_F('content_version') + 1)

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
