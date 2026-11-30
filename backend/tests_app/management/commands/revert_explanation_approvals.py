"""Undo AI explanation drafts that were approved by mistake (found via the panel AuditLog).

Each approval is logged as a Question update whose explanation_draft_status went
'pending' -> ''. Reverting hides the explanation from students again and puts the text
back into the review queue as a pending draft. A question whose explanation was edited
after that approval is left alone. Shows the list only, unless --apply is given.

    python manage.py revert_explanation_approvals --days 2
    python manage.py revert_explanation_approvals --days 2 --user admin --apply
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from panel.models import AuditLog
from tests_app import explanation_drafts as drafts
from tests_app.models import Question


def approvals(days, username=None):
    """[(audit_log, approved_text)] for draft approvals in the last `days` days, newest first."""
    qs = AuditLog.objects.filter(model_name='Savol', action='update',
                                 timestamp__gte=timezone.now() - timedelta(days=days)).select_related('user')
    if username:
        qs = qs.filter(user__username=username)
    out, seen = [], set()
    for log in qs.order_by('-timestamp'):
        changes = log.changes or {}
        if changes.get('explanation_draft_status', {}).get('old') != drafts.PENDING or 'explanation' not in changes:
            continue
        if log.object_id in seen:
            continue
        seen.add(log.object_id)
        out.append((log, changes['explanation']['new']))
    return out


class Command(BaseCommand):
    help = "Xato tasdiqlangan AI izohlarini qayta qoralamaga qaytaradi (avval faqat ro'yxat)."

    def add_arguments(self, parser):
        parser.add_argument('--days', type=int, default=2)
        parser.add_argument('--user', default=None, help='Faqat shu admin tasdiqlaganlari')
        parser.add_argument('--apply', action='store_true', help="Haqiqatda qaytarish")

    def handle(self, *args, days, user, apply, **opts):
        reverted = kept = 0
        with transaction.atomic():
            for log, approved_text in approvals(days, user):
                question = Question.objects.filter(pk=log.object_id).first()
                who = log.user.username if log.user else '-'
                if question is None or question.explanation != approved_text:
                    kept += 1
                    self.stdout.write(f"SKIP q{log.object_id} (o'chirilgan yoki keyin tahrirlangan)")
                    continue
                self.stdout.write(f"q{question.pk} | {who} | {log.timestamp:%Y-%m-%d %H:%M} | {approved_text[:70]}")
                if apply:
                    question.explanation_draft = question.explanation
                    question.explanation = ''
                    question.explanation_draft_status = drafts.PENDING
                    question.save(update_fields=['explanation', 'explanation_draft', 'explanation_draft_status'])
                reverted += 1
        verb = 'reverted' if apply else 'would revert (dry run, add --apply)'
        self.stdout.write(f"{verb}: {reverted}, skipped: {kept}")
