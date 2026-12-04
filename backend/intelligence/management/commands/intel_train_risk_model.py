"""Train dropout risk model with temporal validation (Phase 4).

    python manage.py intel_train_risk_model
    python manage.py intel_train_risk_model --save
"""
import json
from datetime import date, timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from intelligence.models import ModelParameterSet
from intelligence.prediction import (
    FEATURE_NAMES,
    RISK_MODEL_VERSION,
    build_dataset,
    temporal_validation,
    train_logistic,
)


class Command(BaseCommand):
    help = "Dropout risk modelni o'rgatish va temporal validatsiya."

    def add_arguments(self, parser):
        parser.add_argument('--save', action='store_true',
                            help='Modelni ModelParameterSet ga saqlash')
        parser.add_argument('--folds', type=int, default=5,
                            help='Temporal CV fold soni')

    def handle(self, *args, save, folds, **opts):
        now = timezone.now()
        self.stdout.write(f'== {now:%F %T} intel_train_risk_model')

        self.stdout.write('building dataset...')
        dataset = build_dataset()
        self.stdout.write(f'dataset: {len(dataset)} samples, '
                          f'{sum(y for _, y in dataset)} positive (disengaged)')

        if len(dataset) < 30:
            self.stdout.write('insufficient data for training (need 30+)')
            return

        self.stdout.write(f'\ntemporal validation ({folds} folds)...')
        cv_results = temporal_validation(dataset, n_folds=folds)
        for fold in cv_results:
            self.stdout.write(json.dumps(fold, indent=1))

        avg_auc = sum(f['auc'] for f in cv_results) / len(cv_results) if cv_results else 0
        self.stdout.write(f'\navg CV AUC: {avg_auc:.4f}')

        self.stdout.write('\ntraining on full dataset...')
        result = train_logistic(dataset)
        if result is None:
            self.stdout.write('training failed')
            return

        w, b, means, stds, metrics = result
        self.stdout.write(f'full model metrics: {json.dumps(metrics, indent=1)}')

        feature_importance = sorted(
            zip(FEATURE_NAMES, w), key=lambda x: abs(x[1]), reverse=True)
        self.stdout.write('\nfeature importance (|weight|):')
        for name, weight in feature_importance:
            self.stdout.write(f'  {name}: {weight:+.4f}')

        if save:
            if avg_auc < 0.70 and cv_results:
                self.stdout.write(f'\nWARNING: CV AUC {avg_auc:.4f} < 0.70 threshold')
                self.stdout.write('model saved anyway — review before enabling in production')

            ModelParameterSet.objects.update_or_create(
                name='risk_model', version=RISK_MODEL_VERSION,
                defaults={
                    'params': {
                        'weights': w, 'bias': b,
                        'means': means, 'stds': stds,
                        'feature_names': FEATURE_NAMES,
                    },
                    'metrics': {
                        'full': metrics,
                        'cv_folds': cv_results,
                        'avg_cv_auc': round(avg_auc, 4),
                    },
                    'trained_at': now,
                    'dataset_version': f'{len(dataset)} samples as of {date.today()}',
                })
            self.stdout.write('model saved to ModelParameterSet')

        self.stdout.write(f'\n== {timezone.now():%F %T} done')
