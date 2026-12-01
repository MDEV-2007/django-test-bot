"""Benchmark next-answer prediction: baseline vs BKT vs PFA (spec B §1.2, §5). Read-only
unless --save. Time-ordered split: the first 80 % of all observations train, the rest
test; every model only sees answers before the one it predicts (no leakage).

    python manage.py intel_benchmark
    python manage.py intel_benchmark --save   # stores PFA params + metrics (name 'pfa')
    python manage.py intel_benchmark --fit-bkt [--save]
        # also fits BKT params on the train part; --save stores them (name 'bkt', used by the
        # Twin after intel_rebuild_twin) only if they beat the current params on the test part
"""
from dataclasses import asdict
import json

from django.core.management.base import BaseCommand
from django.utils import timezone

from intelligence.models import LearnerSkillState, ModelParameterSet
from intelligence.models_math import bkt, cdm, confidence, evaluation, irt, pfa
from intelligence.observations import all_observations
from intelligence.twin import LOW_CONFIDENCE, TWIN_VERSION, bkt_params


# Rough floor for trying deep knowledge tracing (spec B §1.10); below it DKT overfits.
DKT_MIN_OBSERVATIONS = 100_000


class Command(BaseCommand):
    help = "Baseline, BKT va PFA bashorat sifatini vaqt bo'yicha ajratilgan ma'lumotda solishtiradi."

    def add_arguments(self, parser):
        parser.add_argument('--train', type=float, default=0.8)
        parser.add_argument('--save', action='store_true')
        parser.add_argument('--fit-bkt', action='store_true')

    def handle(self, *args, train, save, fit_bkt, **opts):
        learners = (LearnerSkillState.objects.filter(model_version=TWIN_VERSION)
                    .values_list('profile_id', flat=True).distinct())
        obs = sorted((o for pid in learners for o in all_observations(pid)),
                     key=lambda o: (o.observed_at, o.source, o.source_id))
        if len(obs) < 50:
            self.stdout.write(f'Too few observations ({len(obs)}) for a benchmark.')
            return
        cut = int(len(obs) * train)
        test_idx = range(cut, len(obs))

        def run_bkt(params):
            state, evidence, preds, conf = {}, {}, [], []
            for o in obs:
                key = (o.profile_id, o.topic_id)
                p = state.get(key, params.p_init)
                a, b = evidence.get(key, (1.0, 1.0))
                preds.append(bkt.predict_correct(p, params))
                conf.append(confidence.confidence(a, b))
                state[key] = bkt.update(p, o.correct, params, o.weight)
                evidence[key] = (a + o.correct, b + (not o.correct))
            return preds, conf

        params = bkt_params()
        p_bkt, conf_at = run_bkt(params)

        rows = pfa.features([(o.profile_id, o.topic_id, o.correct) for o in obs])
        model = pfa.fit(rows[:cut])
        p_pfa = [pfa.predict(model, k, s, f) for k, s, f, _ in rows]
        base = sum(o.correct for o in obs[:cut]) / cut

        y = [int(obs[i].correct) for i in test_idx]
        result = {
            'observations': len(obs), 'learners': len(learners), 'train': cut, 'test': len(y),
            'split_at': obs[cut].observed_at.isoformat(),
            'baseline': evaluation.report(y, [base] * len(y)),
            'bkt': evaluation.report(y, [p_bkt[i] for i in test_idx]),
            'pfa': evaluation.report(y, [p_pfa[i] for i in test_idx]),
            'pfa_params': {'gamma': round(model['gamma'], 4), 'rho': round(model['rho'], 4),
                           'skills': len(model['beta'])},
        }
        for name, sel in (('bkt_low_confidence', lambda c: c < LOW_CONFIDENCE),
                          ('bkt_high_confidence', lambda c: c >= LOW_CONFIDENCE)):
            idx = [i for i in test_idx if sel(conf_at[i])]
            if idx:
                result[name] = evaluation.report([int(obs[i].correct) for i in idx], [p_bkt[i] for i in idx])
        # PFA + item difficulty: Rasch b fitted on the TRAIN part only (no leakage).
        rasch = irt.fit([(o.profile_id, o.question_id, int(o.correct)) for o in obs[:cut]], epochs=150)
        rows_i = [(k, s, f, yv, o.question_id) for (k, s, f, yv), o in zip(rows, obs)]
        model_i = pfa.fit_with_difficulty(rows_i[:cut], rasch['b'])
        result['pfa_irt'] = evaluation.report(
            y, [pfa.predict_with_difficulty(model_i, *rows_i[i][:3], rows_i[i][4]) for i in test_idx])
        result['pfa_irt_params'] = {'gamma': round(model_i['gamma'], 4), 'rho': round(model_i['rho'], 4),
                                    'w': round(model_i['w'], 4)}
        result['dkt_ready'] = {'observations': len(obs), 'needed': DKT_MIN_OBSERVATIONS,
                               'ready': len(obs) >= DKT_MIN_OBSERVATIONS}

        # DINA with a provisional Q-matrix (one skill per item = its topic), see cdm.py.
        seq_train = {}
        for o in obs[:cut]:
            seq_train.setdefault((o.profile_id, o.topic_id), []).append(int(o.correct))
        prior, slip, guess = cdm.fit_single_skill(list(seq_train.values()))
        hist, p_dina = {}, []
        for o in obs:
            key = (o.profile_id, o.topic_id)
            p_dina.append(cdm.predict_single_skill(hist.get(key, []), prior, slip, guess))
            hist.setdefault(key, []).append(int(o.correct))
        result['dina_topic_qmatrix'] = evaluation.report(y, [p_dina[i] for i in test_idx])
        result['dina_params'] = {'prior': round(prior, 3), 'slip': round(slip, 3), 'guess': round(guess, 3)}

        fitted = None
        if fit_bkt:
            seqs = {}
            for o in obs[:cut]:
                seqs.setdefault((o.profile_id, o.topic_id), []).append((o.correct, o.weight))
            fitted = bkt.fit_grid(list(seqs.values()))
            p_fit, _ = run_bkt(fitted)
            result['bkt_fitted'] = evaluation.report(y, [p_fit[i] for i in test_idx])
            result['bkt_fitted_params'] = asdict(fitted)
        self.stdout.write(json.dumps(result, indent=1, ensure_ascii=False))
        if save and fitted is not None:
            if result['bkt_fitted']['log_loss'] < result['bkt']['log_loss']:
                ModelParameterSet.objects.update_or_create(
                    name=bkt.MODEL_NAME, version=bkt.MODEL_VERSION,
                    defaults={'params': asdict(fitted), 'metrics': {'test': result['bkt_fitted'],
                                                                    'previous': result['bkt']},
                              'trained_at': timezone.now(),
                              'dataset_version': f"train n={cut} until {obs[cut - 1].observed_at:%F}",
                              'code_version': bkt.MODEL_VERSION})
                self.stdout.write('saved ModelParameterSet bkt / ' + bkt.MODEL_VERSION
                                  + ' — run intel_rebuild_twin --all to apply')
            else:
                self.stdout.write('fitted BKT params did not beat the current ones; nothing saved')

        if save:
            ModelParameterSet.objects.update_or_create(
                name=pfa.MODEL_NAME, version=pfa.MODEL_VERSION,
                defaults={'params': model, 'metrics': result, 'trained_at': timezone.now(),
                          'dataset_version': f"{obs[0].observed_at:%F}..{obs[cut - 1].observed_at:%F} n={cut}",
                          'code_version': f'{pfa.MODEL_VERSION}+{evaluation.MODEL_VERSION}'})
            self.stdout.write('saved ModelParameterSet pfa / ' + pfa.MODEL_VERSION)
