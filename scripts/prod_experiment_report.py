# Read-only A/B experiment report: two student groups side by side (aggregates only, writes nothing).
#
# Settings come from environment variables, so no usernames live in this file:
#   EXP_A, EXP_B       usernames, comma-separated (group A, group B)
#   EXP_START          experiment start date, YYYY-MM-DD (day 0)
#   EXP_BASE_TEST      TestSet id of the baseline test
#   EXP_FINAL_TEST     TestSet id of the final test (optional; defaults to EXP_BASE_TEST)
#
# Run (PowerShell, one line):
#   Get-Content -Raw scripts\prod_experiment_report.py | ssh root@<host> "cd /opt/ilmildizi && docker compose exec -T -e EXP_A=ali,vali -e EXP_B=say,hasan -e EXP_START=2026-12-03 -e EXP_BASE_TEST=12 web python manage.py shell -c 'import sys; exec(sys.stdin.read())'"
#
# Not recorded anywhere yet: whether a student read or listened to an explanation.
import os
from datetime import date, datetime, time, timedelta
from statistics import mean, median

from django.contrib.auth import get_user_model
from django.utils import timezone

from analytics.models import DailyActivity
from learning_loop.models import DailyLearningLoop as L
from tests_app.models import Attempt, RevisionItem

NO_DATA = "MA'LUMOT YO'Q"


def env_list(name):
    return [u.strip() for u in os.environ.get(name, '').split(',') if u.strip()]


start_day = date.fromisoformat(os.environ['EXP_START'])
start = timezone.make_aware(datetime.combine(start_day, time.min))
today = timezone.localdate()
base_test = int(os.environ['EXP_BASE_TEST'])
final_test = int(os.environ.get('EXP_FINAL_TEST') or base_test)
days_in = (today - start_day).days


def fmt(values, digits=1):
    return f'{mean(values):.{digits}f} (median {median(values):.{digits}f}, n={len(values)})' if values else NO_DATA


def pct(a, b):
    return f'{a}/{b} ({100 * a / b:.0f}%)' if b else NO_DATA


def group_report(names):
    users = get_user_model().objects.filter(username__in=names).select_related('profile')
    found = {u.username for u in users}
    missing = sorted(set(names) - found)
    profiles = [u.profile for u in users if hasattr(u, 'profile')]
    n = len(profiles)
    attempts = list(Attempt.objects.filter(profile__in=profiles, is_completed=True, completed_at__gte=start,
                                           is_cheating_flagged=False)
                    .order_by('completed_at').values('id', 'profile_id', 'test_id', 'score', 'wrong_answers'))

    # Baseline = first base-test attempt; final = last final-test attempt that is not the baseline itself.
    base, final = {}, {}
    for a in attempts:
        if a['test_id'] == base_test and a['profile_id'] not in base:
            base[a['profile_id']] = a
    for a in attempts:
        if a['test_id'] == final_test and a['id'] != base.get(a['profile_id'], {}).get('id'):
            final[a['profile_id']] = a
    both = [p for p in base if p in final]

    per_user = {}
    for a in attempts:
        per_user[a['profile_id']] = per_user.get(a['profile_id'], 0) + 1
    revision = RevisionItem.objects.filter(profile__in=profiles)
    loops = L.objects.filter(user__profile__in=profiles, created_at__gte=start)
    active = {}
    for pid, d in DailyActivity.objects.filter(profile__in=profiles, date__gte=start_day).values_list('profile_id', 'date'):
        active.setdefault(pid, set()).add(d)

    def active_on(k):
        day = start_day + timedelta(days=k)
        return pct(sum(day in s for s in active.values()), n) if day <= today else NO_DATA

    return missing, [
        ("O'quvchilar (topilgan)", f'{n} / {len(names)}'),
        ("Boshlang'ich test bali, %", fmt([base[p]['score'] or 0 for p in base])),
        ('Yakuniy test bali, %', fmt([final[p]['score'] or 0 for p in final])),
        ("O'sish (ikkala testni yechganlar), ball", fmt([(final[p]['score'] or 0) - (base[p]['score'] or 0) for p in both])),
        ('Yakunlangan testlar (jami)', len(attempts)),
        ("Testlar / o'quvchi", fmt([per_user.get(p.id, 0) for p in profiles])),
        ("O'rtacha test bali, %", fmt([a['score'] for a in attempts if a['score'] is not None])),
        ('Xato javoblar (jami)', sum(a['wrong_answers'] for a in attempts)),
        ('Xatolar dastasiga tushgan savollar', revision.filter(created_at__gte=start).count()),
        ('Qayta mashq qilgan o\'quvchilar', pct(revision.filter(last_reviewed_at__gte=start)
                                                .values('profile').distinct().count(), n)),
        ("O'zlashtirilgan savollar", revision.filter(mastered=True, last_reviewed_at__gte=start).count()),
        ('Loop sikllari: boshlangan / yakunlangan', f'{loops.count()} / {loops.filter(current_stage=L.STAGE_5_COMPLETED).count()}'),
        ('Loop yakunlagan o\'quvchilar', pct(loops.filter(current_stage=L.STAGE_5_COMPLETED)
                                              .values('user').distinct().count(), n)),
        ("Faol kunlar / o'quvchi", fmt([len(active.get(p.id, ())) for p in profiles])),
        ('Faol: 1-kun', active_on(1)),
        ('Faol: 3-kun', active_on(3)),
        ('Faol: 7-kun', active_on(7)),
        ('Faol: oxirgi 3 kunda', pct(sum(any(d >= today - timedelta(days=2) for d in s) for s in active.values()), n)),
        ('AI izohini ko\'rgan / tinglagan', NO_DATA),
    ]


names_a, names_b = env_list('EXP_A'), env_list('EXP_B')
assert names_a and names_b, 'EXP_A va EXP_B bo\'sh'
assert not set(names_a) & set(names_b), 'bir o\'quvchi ikkala guruhda'
missing_a, rows_a = group_report(names_a)
missing_b, rows_b = group_report(names_b)

print(f'=== TAJRIBA: {start_day} dan beri {days_in} kun | test {base_test} -> {final_test} ===')
print(f"{'':<42} {'A guruh':<34} B guruh")
for (label, a), (_, b) in zip(rows_a, rows_b):
    print(f'{label:<42} {str(a):<34} {b}')
for label, missing in (('A', missing_a), ('B', missing_b)):
    if missing:
        print(f"\n{label} guruhda topilmagan username'lar: {', '.join(missing)}")
