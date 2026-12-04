"""Cluster active learners into segments and save results (Phase 4).

    python manage.py intel_segment_learners
    python manage.py intel_segment_learners --save --k 4
"""
import json

from django.core.management.base import BaseCommand
from django.utils import timezone

from intelligence.models import ModelParameterSet
from intelligence.prediction import (
    SEGMENT_MODEL_VERSION,
    describe_segments,
    segment_learners,
)


class Command(BaseCommand):
    help = "O'quvchilarni klasterlash va segment tavsiflarini saqlash."

    def add_arguments(self, parser):
        parser.add_argument('--save', action='store_true',
                            help='Natijalarni ModelParameterSet ga saqlash')
        parser.add_argument('--k', type=int, default=None,
                            help='Klasterlar soni (default: avtomatik)')

    def handle(self, *args, save, k, **opts):
        now = timezone.now()
        self.stdout.write(f'== {now:%F %T} intel_segment_learners')

        result = segment_learners(k=k)
        if result is None:
            self.stdout.write('insufficient data for clustering (need 4+ learners with 30+ days)')
            return

        self.stdout.write(f'clustered {len(result["profile_ids"])} learners into {result["k"]} segments')
        self.stdout.write(f'silhouette score: {result["silhouette"]}')

        segments = describe_segments(result)
        for seg in segments:
            self.stdout.write(f'\n--- Segment {seg["segment_id"]}: {seg["label"]} ({seg["size"]} learners) ---')
            self.stdout.write(json.dumps(seg['centroid_features'], indent=1))

        if save:
            ModelParameterSet.objects.update_or_create(
                name='learner_segments', version=SEGMENT_MODEL_VERSION,
                defaults={
                    'params': {
                        'centroids': result['centroids'],
                        'means': result['means'],
                        'stds': result['stds'],
                        'feature_names': result['feature_names'],
                    },
                    'metrics': {
                        'k': result['k'],
                        'silhouette': result['silhouette'],
                        'n_learners': len(result['profile_ids']),
                        'segments': [{
                            'segment_id': s['segment_id'],
                            'label': s['label'],
                            'size': s['size'],
                            'centroid_features': s['centroid_features'],
                        } for s in segments],
                    },
                    'trained_at': now,
                })
            self.stdout.write('\nsaved to ModelParameterSet')

        self.stdout.write(f'\n== {timezone.now():%F %T} done')
