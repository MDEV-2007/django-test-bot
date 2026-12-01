"""Report questions whose visible text is identical within a subject (read-only).

Duplicates split one learner's evidence for a question across copies and get tagged
separately; this lists them so content owners can merge or archive copies.

    python manage.py intel_duplicate_questions [--subject Tarix] [--show 20]
    python manage.py intel_duplicate_questions --archive-safe [--apply]
        # archives copies that are in no real (non-random) test set, keeping at least one
        # copy per group; prints the archived ids (answer history is kept)
    python manage.py intel_duplicate_questions --restore 12,34,56
"""
import re

from django.core.management.base import BaseCommand
from django.utils.html import strip_tags

from tests_app.models import Question


def normalize(body):
    text = re.sub(r'\s+', ' ', strip_tags(body or '')).strip().lower()
    return re.sub(r"[’‘`ʻʼ]", "'", text)


def duplicate_groups(subject_name=None):
    qs = (Question.objects.filter(is_archived=False).exclude(body='').select_related('subject')
          .prefetch_related('choices'))
    if subject_name:
        qs = qs.filter(subject__name=subject_name)
    groups = {}
    for q in qs.order_by('id'):
        text = normalize(q.body)
        if len(text) < 20:  # very short texts ("Rasmni tanlang") collide by design
            continue
        # Same stem with different options ("…javobni aniqlang") is a different question.
        options = tuple(sorted(normalize(c.text) for c in q.choices.all()))
        groups.setdefault((q.subject.name if q.subject else '-', text, options), []).append(q.id)
    return {k: v for k, v in groups.items() if len(v) > 1}


def safe_archive_plan(groups):
    """Copies to archive: never one used by a real (non-random) test set, and each group
    keeps at least one active copy (its real-test copies, else the oldest)."""
    from tests_app.models import TestSet
    real = set(TestSet.objects.filter(is_random=False).values_list('questions', flat=True))
    plan = []
    for ids in groups.values():
        keep = {i for i in ids if i in real} or {min(ids)}
        plan += [i for i in ids if i not in keep]
    return sorted(plan)


class Command(BaseCommand):
    help = "Bir xil matnli savollar (dublikatlar) hisobotini chiqaradi."

    def add_arguments(self, parser):
        parser.add_argument('--subject', default=None)
        parser.add_argument('--show', type=int, default=20)
        parser.add_argument('--archive-safe', action='store_true')
        parser.add_argument('--apply', action='store_true')
        parser.add_argument('--restore', default='')

    def handle(self, *args, subject, show, archive_safe, apply, restore, **opts):
        if restore:
            ids = [int(x) for x in restore.split(',') if x.strip()]
            n = Question.objects.filter(id__in=ids).update(is_archived=False)
            self.stdout.write(f'restored {n}')
            return
        groups = duplicate_groups(subject)
        if archive_safe:
            plan = safe_archive_plan(groups)
            if apply:
                Question.objects.filter(id__in=plan).update(is_archived=True)
            verb = 'archived' if apply else 'would archive (dry run, add --apply)'
            self.stdout.write(f'{verb} {len(plan)}: ' + ','.join(map(str, plan)))
            return
        extra = sum(len(ids) - 1 for ids in groups.values())
        by_subject = {}
        for (subj, *_), ids in groups.items():
            by_subject[subj] = by_subject.get(subj, 0) + len(ids) - 1
        self.stdout.write(f'{len(groups)} groups, {extra} extra copies; by subject: {by_subject}')
        for (subj, text, _), ids in sorted(groups.items(), key=lambda kv: -len(kv[1]))[:show]:
            self.stdout.write(f'{subj} | {ids} | {text[:80]}')
