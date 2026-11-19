"""Hash every not-yet-hashed question and record it as its current version (G4).

Run once after deploying migration 0042 (and safely any time later; it only touches
questions without a hash). Without it nothing breaks: an unhashed question that already
has answers gets a new version on its first edit, because its earlier content is unknown.
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from tests_app.models import Question, QuestionRevision
from tests_app.versioning import fingerprint, lock_question, snapshot


class Command(BaseCommand):
    help = "Savollarning kontent xeshini to'ldiradi va joriy versiyani yozadi (G4)."

    def add_arguments(self, parser):
        parser.add_argument('--batch', type=int, default=500)
        parser.add_argument('--limit', type=int, default=0,
                            help='Stop after this many questions (0 = all). For a first test run.')
        parser.add_argument('--dry-run', action='store_true', help='Only count; write nothing.')

    def handle(self, *args, batch, limit, dry_run, **options):
        total = Question.objects.filter(content_hash='').count()
        self.stdout.write(f"Xeshsiz savollar: {total}.")
        if dry_run:
            self.stdout.write("--dry-run: hech narsa yozilmadi.")
            return
        done = 0
        while not (limit and done >= limit):
            questions = list(
                Question.objects.filter(content_hash='')
                .prefetch_related('choices', 'matching_pairs', 'accepted_answers', 'sub_questions')
                .order_by('id')[:min(batch, limit - done) if limit else batch]
            )
            if not questions:
                break
            for question in questions:
                # Safe while teachers edit: lock the row (like every edit flow) and skip a
                # question an editor hashed meanwhile, instead of overwriting its hash.
                with transaction.atomic():
                    lock_question(question)
                    if question.content_hash:
                        continue
                    digest = fingerprint(question)
                    Question.objects.filter(pk=question.pk).update(content_hash=digest)
                    QuestionRevision.objects.get_or_create(
                        question=question,
                        version=question.content_version,
                        defaults={'content_hash': digest, 'snapshot': snapshot(question)},
                    )
                    done += 1
        self.stdout.write(f"{done} ta savol xeshlandi.")
