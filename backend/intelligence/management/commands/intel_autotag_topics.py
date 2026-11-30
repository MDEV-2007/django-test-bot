"""Tag untagged questions without human review, only where two AI runs agree.

Default is a trial: nothing is saved, every question is printed with both answers so a
sample can be checked. --apply saves agreed topics; --revert undoes all auto tags.
Each question costs 2 Groq calls 13 s apart (rate limit): 20 questions ≈ 9 minutes.

    python manage.py intel_autotag_topics --subject Tarix --limit 20
    python manage.py intel_autotag_topics --subject Tarix --limit 100 --apply
    python manage.py intel_autotag_topics --subject Tarix --revert
"""
from django.core.management.base import BaseCommand, CommandError
from django.utils.html import strip_tags

from tests_app.models import Subject

from intelligence import topic_suggest


class Command(BaseCommand):
    help = "AI ikki marta bir xil javob bergan savollarga mavzu qo'yadi (avval sinov)."

    def add_arguments(self, parser):
        parser.add_argument('--subject', required=True, help="Fan nomi, masalan: Tarix")
        parser.add_argument('--limit', type=int, default=20)
        parser.add_argument('--apply', action='store_true')
        parser.add_argument('--revert', action='store_true')

    def handle(self, *args, subject, limit, apply, revert, **opts):
        subj = Subject.objects.filter(name=subject).first()
        if subj is None:
            raise CommandError(f'Subject not found: {subject}')
        if revert:
            self.stdout.write(f'reverted: {topic_suggest.revert_autotags(subj)}')
            return
        self.stdout.write(f'{subj.name}: model {topic_suggest._model_label()}, up to {limit} questions, ~{limit * 26 // 60 + 1} min '
                          '(each line appears as soon as that question is done)')
        self.stdout.flush()
        rows = []
        for i, (question, first, second, applied) in enumerate(topic_suggest.iter_autotag(subj, limit, apply=apply), 1):
            rows.append((question, first, second, applied))
            mark = 'APPLIED' if applied else ('AGREE' if first is not None and first == second else 'NO')
            self.stdout.write(f"{i:3}. {mark:7} | q{question.id} | {first.title if first else '-'} | "
                              f"{second.title if second else '-'} | {strip_tags(question.body)[:90]}")
            self.stdout.flush()
        if len(rows) < limit and len(rows) >= 3 and all(a is None and b is None for _, a, b, _ in rows[-3:]):
            self.stdout.write("STOPPED: AI 3 savolda javob bermadi (ehtimol kunlik limit tugagan) — keyinroq qayta ishga tushiring.")
        agreed = sum(1 for _, a, b, _ in rows if a is not None and a == b)
        verb = 'applied' if apply else 'would apply (trial, add --apply)'
        self.stdout.write(f'{len(rows)} questions, {agreed} agreed, {verb}: '
                          f'{sum(1 for r in rows if r[3]) if apply else agreed}')
        if apply and agreed:
            self.stdout.write('Next: panel "Bilim holatini qayta hisoblash" or intel_rebuild_twin --all')
