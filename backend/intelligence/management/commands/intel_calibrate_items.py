"""Calibrate item difficulty across all completed tests (Rasch, optional 2PL), compare on
held-out responses, and optionally store item params (read-only unless --save).

    python manage.py intel_calibrate_items [--two-pl] [--save]

--save writes ModelParameterSet('irt', irt-1.0.0) with {'b': {question_id: b}, 'a': {...}};
the Learning Loop uses b to pick questions near the learner's level. Learner abilities
are not stored. The certificate scorer (tests_app/services/rasch.py) is not affected.
"""
import json

from django.core.management.base import BaseCommand
from django.utils import timezone

from tests_app.models import AttemptAnswer, Question

from intelligence.models import ModelParameterSet
from intelligence.models_math import evaluation, irt

MIN_PER_ITEM, MIN_PER_PERSON = 8, 5


def responses():
    rows = (AttemptAnswer.objects.filter(attempt__is_completed=True,
                                         question__question_type__in=Question.SINGLE_ANSWER_TYPES)
            .exclude(selected_choice__isnull=True)
            .order_by('answered_at', 'id').values_list('attempt__profile_id', 'question_id', 'is_correct'))
    rows = [(p, i, int(y)) for p, i, y in rows]
    per_item, per_person = {}, {}
    for p, i, _ in rows:
        per_item[i] = per_item.get(i, 0) + 1
        per_person[p] = per_person.get(p, 0) + 1
    return [r for r in rows if per_item[r[1]] >= MIN_PER_ITEM and per_person[r[0]] >= MIN_PER_PERSON]


class Command(BaseCommand):
    help = "Savollar qiyinligini (Rasch/2PL) butun bank bo'yicha kalibrlaydi."

    def add_arguments(self, parser):
        parser.add_argument('--two-pl', action='store_true')
        parser.add_argument('--save', action='store_true')

    def handle(self, *args, two_pl, save, **opts):
        data = responses()
        if len(data) < 200:
            self.stdout.write(f'Too few responses ({len(data)}).')
            return
        cut = int(len(data) * 0.8)
        result = {'responses': len(data), 'items': len({i for _, i, _ in data}),
                  'persons': len({p for p, _, _ in data})}
        for name, flag in (('rasch', False), ('2pl', True)) if two_pl else (('rasch', False),):
            model = irt.fit(data[:cut], two_pl=flag)
            test = [r for r in data[cut:] if r[0] in model['theta'] and r[1] in model['b']]
            result[name] = evaluation.report(
                [y for *_, y in test], [irt.prob(model['theta'][p], model['b'][i], model['a'][i]) for p, i, _ in test])
            fit_ms = irt.outfit(data[:cut], model)
            result[name]['misfit_items_outfit_gt_1.3'] = sum(v > 1.3 for v in fit_ms.values())
        self.stdout.write(json.dumps(result, indent=1))
        if save:
            final = irt.fit(data, two_pl=two_pl)
            ModelParameterSet.objects.update_or_create(
                name='irt', version=irt.MODEL_VERSION,
                defaults={'params': {'b': {str(i): round(v, 3) for i, v in final['b'].items()},
                                     'a': {str(i): round(v, 3) for i, v in final['a'].items()},
                                     'model': '2pl' if two_pl else 'rasch'},
                          'metrics': result, 'trained_at': timezone.now(),
                          'dataset_version': f"{len(data)} responses", 'code_version': irt.MODEL_VERSION})
            self.stdout.write(f"saved ModelParameterSet irt / {irt.MODEL_VERSION} ({len(final['b'])} items)")
