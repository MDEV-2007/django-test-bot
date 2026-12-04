"""Scheduled calibration pipeline: IRT item calibration + BKT benchmark + item quality
flags, designed for periodic (weekly) execution. Read-only unless --save.

    python manage.py intel_scheduled_calibration
    python manage.py intel_scheduled_calibration --save --fit-bkt
"""
import json

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.utils import timezone

from intelligence.models import ModelParameterSet
from intelligence.models_math import irt


class Command(BaseCommand):
    help = "IRT kalibrlash, BKT benchmark va savol sifati tekshiruvini birgalikda ishga tushiradi."

    def add_arguments(self, parser):
        parser.add_argument('--save', action='store_true', help='Natijalarni ModelParameterSet ga saqlash')
        parser.add_argument('--fit-bkt', action='store_true', help='BKT parametrlarini moslashtirish')
        parser.add_argument('--two-pl', action='store_true', help='2PL modelni ham sinash')

    def handle(self, *args, save, fit_bkt, two_pl, **opts):
        now = timezone.now()
        self.stdout.write(f'== {now:%F %T} intel_scheduled_calibration')

        # Step 1: Item calibration (IRT)
        self.stdout.write('\n--- Step 1: IRT item calibration ---')
        cal_args = []
        if two_pl:
            cal_args.append('--two-pl')
        if save:
            cal_args.append('--save')
        call_command('intel_calibrate_items', *cal_args, stdout=self.stdout)

        # Step 2: Benchmark (BKT vs PFA vs DINA)
        self.stdout.write('\n--- Step 2: Model benchmark ---')
        bench_args = []
        if fit_bkt:
            bench_args.append('--fit-bkt')
        if save:
            bench_args.append('--save')
        call_command('intel_benchmark', *bench_args, stdout=self.stdout)

        # Step 3: Item quality analysis
        self.stdout.write('\n--- Step 3: Item quality analysis ---')
        report = item_quality_report()
        self.stdout.write(json.dumps(report, indent=1, ensure_ascii=False))

        if save and report['items_analyzed'] > 0:
            ModelParameterSet.objects.update_or_create(
                name='item_quality', version='item-quality-1.0.0',
                defaults={
                    'params': {},
                    'metrics': report,
                    'trained_at': now,
                    'dataset_version': f"{report['items_analyzed']} items, {report['responses']} responses",
                    'code_version': irt.MODEL_VERSION,
                })
            self.stdout.write(f"saved item_quality metrics: {report['misfit_count']} misfit, "
                              f"{report['low_discrimination_count']} low discrimination")

        self.stdout.write(f'\n== {timezone.now():%F %T} done')


def item_quality_report():
    """Analyze item bank quality using IRT outfit and discrimination."""
    from intelligence.management.commands.intel_calibrate_items import responses

    data = responses()
    if len(data) < 200:
        return {'items_analyzed': 0, 'responses': len(data), 'reason': 'insufficient data'}

    model = irt.fit(data)
    outfit = irt.outfit(data, model)

    misfit_items = sorted(
        [{'item_id': int(i), 'outfit': round(v, 3)} for i, v in outfit.items() if v > 1.3],
        key=lambda x: -x['outfit'],
    )
    per_item_correct = {}
    per_item_total = {}
    for _, item_id, correct in data:
        per_item_total[item_id] = per_item_total.get(item_id, 0) + 1
        per_item_correct[item_id] = per_item_correct.get(item_id, 0) + correct

    low_disc = []
    for item_id in model['b']:
        n = per_item_total.get(int(item_id), 0)
        if n < 10:
            continue
        p = per_item_correct.get(int(item_id), 0) / n
        if p > 0.95 or p < 0.05:
            low_disc.append({'item_id': int(item_id), 'p_value': round(p, 3), 'n': n,
                             'issue': 'too_easy' if p > 0.95 else 'too_hard'})

    return {
        'items_analyzed': len(model['b']),
        'responses': len(data),
        'misfit_count': len(misfit_items),
        'misfit_items': misfit_items[:20],
        'low_discrimination_count': len(low_disc),
        'low_discrimination_items': low_disc[:20],
        'difficulty_range': {
            'min': round(min(model['b'].values()), 3),
            'max': round(max(model['b'].values()), 3),
            'mean': round(sum(model['b'].values()) / len(model['b']), 3),
        } if model['b'] else None,
    }
