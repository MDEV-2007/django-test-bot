"""Report questions whose visible text is identical within a subject (read-only).

Duplicates split one learner's evidence for a question across copies and get tagged
separately; this lists them so content owners can merge or archive copies.

    python manage.py intel_duplicate_questions [--subject Tarix] [--show 20]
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


class Command(BaseCommand):
    help = "Bir xil matnli savollar (dublikatlar) hisobotini chiqaradi."

    def add_arguments(self, parser):
        parser.add_argument('--subject', default=None)
        parser.add_argument('--show', type=int, default=20)

    def handle(self, *args, subject, show, **opts):
        groups = duplicate_groups(subject)
        extra = sum(len(ids) - 1 for ids in groups.values())
        by_subject = {}
        for (subj, *_), ids in groups.items():
            by_subject[subj] = by_subject.get(subj, 0) + len(ids) - 1
        self.stdout.write(f'{len(groups)} groups, {extra} extra copies; by subject: {by_subject}')
        for (subj, text, _), ids in sorted(groups.items(), key=lambda kv: -len(kv[1]))[:show]:
            self.stdout.write(f'{subj} | {ids} | {text[:80]}')
