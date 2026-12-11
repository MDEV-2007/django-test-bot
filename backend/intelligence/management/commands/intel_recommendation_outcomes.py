"""Did following a recommendation help? (audit LI-03). Read-only.

For every recommendation shown in the window, look at the learner's evidence on the target
topic in the `--horizon` days after it was shown: number of answers, accuracy, and mastery
change (p_after of the last event minus p_before of the first). Accepted and not-accepted
recommendations are reported side by side per action type. Revision recommendations have
no topic, so they use revision attempts (count and accuracy) instead.

This is observational: learners who accept differ from those who don't, so a gap is a
signal to test with an experiment, not proof of effect.

    python manage.py intel_recommendation_outcomes
    python manage.py intel_recommendation_outcomes --days 60 --horizon 7
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from intelligence.models import LearnerSkillEvent, Recommendation
from intelligence.twin import TWIN_VERSION
from tests_app.models import RevisionAttempt


def _topic_outcome(rec, end):
    events = list(LearnerSkillEvent.objects.filter(
        profile_id=rec.profile_id, topic_id=rec.target_topic_id, model_version=TWIN_VERSION,
        observed_at__gt=rec.shown_at, observed_at__lte=end).order_by('observed_at')
        .values_list('is_correct', 'p_before', 'p_after'))
    if not events:
        return 0, 0, None
    return len(events), sum(1 for e in events if e[0]), events[-1][2] - events[0][1]


def _revision_outcome(rec, end):
    rows = list(RevisionAttempt.objects.filter(
        profile_id=rec.profile_id, answered_at__gt=rec.shown_at, answered_at__lte=end)
        .values_list('is_correct', flat=True))
    return len(rows), sum(rows), None


def summarize(days=30, horizon=7, now=None):
    """{(action_type, accepted): {'recs', 'active', 'answers', 'correct', 'deltas'}}"""
    now = now or timezone.now()
    since = now - timedelta(days=days + horizon)
    out = {}
    recs = Recommendation.objects.filter(shown_at__gte=since, shown_at__lte=now - timedelta(days=horizon))
    for rec in recs.iterator():
        end = rec.shown_at + timedelta(days=horizon)
        if rec.target_topic_id:
            n, correct, delta = _topic_outcome(rec, end)
        else:
            n, correct, delta = _revision_outcome(rec, end)
        row = out.setdefault((rec.action_type, rec.accepted_at is not None),
                             {'recs': 0, 'active': 0, 'answers': 0, 'correct': 0, 'deltas': []})
        row['recs'] += 1
        row['active'] += n > 0
        row['answers'] += n
        row['correct'] += correct
        if delta is not None:
            row['deltas'].append(delta)
    return out


class Command(BaseCommand):
    help = "Tavsiyadan keyingi N kunda o'quvchi natijasi: qabul qilingan va qilinmaganlar."

    def add_arguments(self, parser):
        parser.add_argument('--days', type=int, default=30, help="Shu kunlar ichida ko'rsatilgan tavsiyalar")
        parser.add_argument('--horizon', type=int, default=7, help="Tavsiyadan keyin necha kun kuzatiladi")

    def handle(self, *args, days, horizon, **opts):
        data = summarize(days, horizon)
        self.stdout.write(f'== intel_recommendation_outcomes: last {days}d, horizon {horizon}d (observational)')
        if not data:
            self.stdout.write('no recommendations old enough to measure')
            return
        self.stdout.write(f"{'type':<11}{'accepted':>9}{'recs':>6}{'active':>8}{'answers':>9}"
                          f"{'accuracy':>10}{'mastery Δ':>11}")
        for (action, accepted), r in sorted(data.items()):
            acc = f"{r['correct'] / r['answers']:.0%}" if r['answers'] else '—'
            delta = f"{sum(r['deltas']) / len(r['deltas']):+.3f}" if r['deltas'] else '—'
            self.stdout.write(f"{action:<11}{'yes' if accepted else 'no':>9}{r['recs']:>6}{r['active']:>8}"
                              f"{r['answers']:>9}{acc:>10}{delta:>11}")
