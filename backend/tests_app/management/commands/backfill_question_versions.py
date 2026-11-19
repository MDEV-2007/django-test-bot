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

    def handle(self, *args, batch, **options):
        done = 0
        while True:
            questions = list(
                Question.objects.filter(content_hash='')
                .prefetch_related('choices', 'matching_pairs', 'accepted_answers', 'sub_questions')
                .order_by('id')[:batch]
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
