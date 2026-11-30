"""Tag CEFR exam questions with their skill topic (Listening/Reading/Writing) from the
section they belong to — a fact, so no AI and no review needed. Trial by default.
Recorded like auto tags (model_name 'auto:rule-section-skill'), so
`intel_autotag_topics --subject "Ingliz tili" --revert` undoes it.

    python manage.py intel_tag_cefr_skills [--apply]
"""
import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from learning.models import Topic
from tests_app.models import Question, Subject

from intelligence.models import TopicSuggestion

TAXONOMY = Path(__file__).resolve().parents[2] / 'data' / 'taxonomy_ingliz_tili.json'
MODEL_NAME = 'auto:rule-section-skill'


class Command(BaseCommand):
    help = "CEFR savollariga bo'lim ko'nikmasi bo'yicha mavzu qo'yadi (AI'siz)."

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, apply, **opts):
        data = json.loads(TAXONOMY.read_text(encoding='utf-8'))
        subject = Subject.objects.filter(name=data['subject']).first()
        if subject is None:
            raise CommandError(f"Subject not found: {data['subject']}")
        slug = lambda key: f"{subject.slug}-{data['version']}-{key}"  # noqa: E731 — same rule as intel_seed_topics
        by_skill = {}
        for item in data['topics']:
            topic = Topic.objects.filter(slug=slug(item['key'])).first()
            if topic is None:
                raise CommandError(f"Seed the topics first: intel_seed_topics {TAXONOMY.name}")
            by_skill[item['section_skill']] = topic
        qs = Question.objects.filter(subject=subject, topic__isnull=True, section__skill__in=by_skill,
                                     topic_suggestion__isnull=True).select_related('section')
        counts = {}
        with transaction.atomic():
            for q in qs:
                topic = by_skill[q.section.skill]
                counts[topic.title] = counts.get(topic.title, 0) + 1
                if apply and Question.objects.filter(pk=q.pk, topic__isnull=True).update(topic=topic):
                    TopicSuggestion.objects.create(
                        question=q, suggested_topic=topic, final_topic=topic, status=TopicSuggestion.ACCEPTED,
                        model_name=MODEL_NAME, reviewed_at=timezone.now())
        verb = 'applied' if apply else 'would apply (trial, add --apply)'
        self.stdout.write(f"{verb}: {sum(counts.values())} {counts}")
