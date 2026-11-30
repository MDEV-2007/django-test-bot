"""Create the approved topic list (Knowledge Graph v1) for one subject. Additive only.

Topics marked "reuse" must already exist (matched by title within the subject); the rest
are created once (matched by slug, so re-running changes nothing).

    python manage.py intel_seed_topics intelligence/data/taxonomy_tarix.json --dry-run
    python manage.py intel_seed_topics intelligence/data/taxonomy_tarix.json
"""
import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from learning.models import Topic
from tests_app.models import Subject


class Command(BaseCommand):
    help = "Tasdiqlangan mavzular ro'yxatini bazaga qo'shadi (faqat qo'shadi)."

    def add_arguments(self, parser):
        parser.add_argument('file')
        parser.add_argument('--dry-run', action='store_true')

    def handle(self, *args, file, dry_run, **opts):
        path = Path(file)
        if not path.is_absolute():
            path = Path(__file__).resolve().parents[3] / path
        data = json.loads(path.read_text(encoding='utf-8'))
        subject = Subject.objects.filter(name=data['subject']).first()
        if subject is None:
            raise CommandError(f"Subject not found: {data['subject']}")

        created = reused = existing = 0
        with transaction.atomic():
            for order, item in enumerate(data['topics'], start=1):
                slug = f"{subject.slug}-{data['version']}-{item['key']}"
                if item.get('reuse'):
                    topic = Topic.objects.filter(subject=subject, title=item['title']).first()
                    if topic is None:
                        raise CommandError(f"Topic to reuse not found: {item['title']}")
                    reused += 1
                    continue
                if Topic.objects.filter(slug=slug).exists():
                    existing += 1
                    continue
                Topic.objects.create(slug=slug, title=item['title'], description=item.get('description', ''),
                                     subject=subject, order=order)
                created += 1
            if dry_run:
                transaction.set_rollback(True)
        self.stdout.write(f"{data['version']}: created {created}, reused {reused}, already present {existing}"
                          + (' (dry run, nothing saved)' if dry_run else ''))
