"""Fit forgetting parameters from revision outcomes. Compares predicted retention
to actual revision correctness, optimizes base_rate and spacing_gain.

    python manage.py intel_fit_forgetting
    python manage.py intel_fit_forgetting --save
"""
import json
import math

from django.core.management.base import BaseCommand
from django.utils import timezone

from intelligence.models import ModelParameterSet
from intelligence.models_math import evaluation, forgetting


MIN_OBSERVATIONS = 50


class Command(BaseCommand):
    help = "RevisionAttempt natijalaridan forgetting parametrlarini moslashtirish."

    def add_arguments(self, parser):
        parser.add_argument('--save', action='store_true', help='Natijalarni ModelParameterSet ga saqlash')

    def handle(self, *args, save, **opts):
        now = timezone.now()
        self.stdout.write(f'== {now:%F %T} intel_fit_forgetting')

        data = revision_dataset()
        self.stdout.write(f'observations: {len(data)}')

        if len(data) < MIN_OBSERVATIONS:
            self.stdout.write(f'insufficient data (need {MIN_OBSERVATIONS}+)')
            return

        best_params, best_loss = grid_search(data)
        self.stdout.write(f'best: base_rate={best_params[0]:.3f}, spacing_gain={best_params[1]:.3f}')
        self.stdout.write(f'brier: {best_loss:.4f}')

        y = [d['correct'] for d in data]
        p_pred = [predict(d, best_params[0], best_params[1]) for d in data]
        metrics = evaluation.report(y, p_pred)
        self.stdout.write(json.dumps(metrics, indent=1))

        # Compare to current defaults
        default_pred = [predict(d, 0.25, 0.8) for d in data]
        default_metrics = evaluation.report(y, default_pred)
        self.stdout.write(f'\ndefault (0.25, 0.8): brier={default_metrics["brier"]}')
        improvement = default_metrics['brier'] - metrics['brier']
        self.stdout.write(f'improvement: {improvement:.4f} brier')

        if save:
            ModelParameterSet.objects.update_or_create(
                name=forgetting.MODEL_NAME, version=forgetting.MODEL_VERSION,
                defaults={
                    'params': {'base_rate': best_params[0], 'spacing_gain': best_params[1]},
                    'metrics': {**metrics, 'default_brier': default_metrics['brier'],
                                'improvement': round(improvement, 4)},
                    'trained_at': now,
                    'dataset_version': f'{len(data)} revision outcomes',
                    'code_version': forgetting.MODEL_VERSION,
                })
            self.stdout.write('saved forgetting params')

        self.stdout.write(f'\n== {timezone.now():%F %T} done')


def revision_dataset():
    """Build (interval_days, successful_reviews_before, is_correct) from RevisionAttempt."""
    from tests_app.models import RevisionAttempt

    attempts = (RevisionAttempt.objects
                .filter(answered_at__isnull=False)
                .select_related('item')
                .order_by('profile_id', 'item_id', 'answered_at'))

    data = []
    prev = {}
    for ra in attempts.iterator():
        key = (ra.profile_id, ra.item_id)
        if key in prev:
            last_at, n_correct = prev[key]
            days = (ra.answered_at - last_at).total_seconds() / 86400
            if days > 0:
                data.append({
                    'days': days,
                    'reviews': n_correct,
                    'correct': int(ra.is_correct),
                })
        prev[key] = (ra.answered_at, prev.get(key, (None, 0))[1] + (1 if ra.is_correct else 0))

    return data


def predict(obs, base_rate, spacing_gain):
    rate = forgetting.decay_rate(base_rate, obs['reviews'], spacing_gain)
    return max(0.01, min(0.99, forgetting.retention(obs['days'], rate)))


def grid_search(data):
    best_params = (0.25, 0.8)
    best_loss = float('inf')

    for br_int in range(5, 80, 5):
        base_rate = br_int / 100
        for sg_int in range(0, 200, 10):
            spacing_gain = sg_int / 100
            predictions = [predict(d, base_rate, spacing_gain) for d in data]
            y = [d['correct'] for d in data]
            loss = evaluation.brier(y, predictions)
            if loss < best_loss:
                best_loss = loss
                best_params = (base_rate, spacing_gain)

    return best_params, best_loss
