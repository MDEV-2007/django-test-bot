# Read-only product metrics for docs/audit/PRODUCT_AUDIT_2026-11-29.md.
# Prints aggregates only (no names, phones, ids). Writes nothing.
# Run: Get-Content scripts\prod_product_metrics.py | ssh root@<host> "cd /opt/ilmildizi && docker compose exec -T web python manage.py shell -c 'import sys; exec(sys.stdin.read())'"
from datetime import timedelta

from django.db.models import Count, Q, Sum
from django.utils import timezone

from accounts.models import Profile
from analytics.models import DailyActivity, ProductEvent, SignupSource
from battles.models import Battle
from learning_loop.models import DailyLearningLoop
from premium.models import Payment
from tests_app.models import Attempt, Question, RevisionItem, TestSet

today = timezone.localdate()
now = timezone.now()
d30 = now - timedelta(days=30)
students = Profile.objects.filter(role='student')


def p(label, value):
    print(f'{label:<45} {value}')


def pct(a, b):
    return f'{a}/{b} ({100 * a / b:.1f}%)' if b else f'{a}/0'


print('=== FOYDALANUVCHILAR ===')
p('Jami o\'quvchi', students.count())
for days in (1, 7, 30):
    p(f'Yangi ro\'yxat, oxirgi {days} kun', students.filter(created_at__gte=now - timedelta(days=days)).count())
first_act = DailyActivity.objects.order_by('date').values_list('date', flat=True).first()
p('DailyActivity yozuvi boshlangan sana', first_act)
act = DailyActivity.objects.filter(profile__role='student')
p('DAU (bugun)', act.filter(date=today).count())
p('WAU', act.filter(date__gt=today - timedelta(days=7)).values('profile').distinct().count())
p('MAU', act.filter(date__gt=today - timedelta(days=30)).values('profile').distinct().count())
wal3 = (act.filter(date__gt=today - timedelta(days=7)).values('profile')
        .annotate(n=Count('date', distinct=True)).filter(n__gte=3).count())
p('WAL-3 (7 kunda >=3 faol kun)', wal3)
p('Oylik o\'rtacha faol kun / MAU', round(
    act.filter(date__gt=today - timedelta(days=30)).count()
    / max(1, act.filter(date__gt=today - timedelta(days=30)).values('profile').distinct().count()), 2))

print('\n=== RETENTION (ro\'yxat kunidan keyin N-kunda faol) ===')
if first_act:
    days_by = {}
    for pid, d in act.filter(date__gte=first_act).values_list('profile_id', 'date'):
        days_by.setdefault(pid, set()).add(d)
    for n in (1, 7, 30):
        cohort = students.filter(created_at__date__gte=first_act,
                                 created_at__date__lte=today - timedelta(days=n))
        hit = total = 0
        for pid, created in cohort.values_list('id', 'created_at'):
            c = timezone.localtime(created).date()
            total += 1
            # +-1 kun oyna: D7 = 6..8-kunlardan birida faol
            if any(c + timedelta(days=k) in days_by.get(pid, ()) for k in range(max(1, n - 1), n + 2)):
                hit += 1
        p(f'D{n}', pct(hit, total))

print('\n=== AKTIVATSIYA (oxirgi 30 kun ro\'yxatdan o\'tganlar) ===')
new = students.filter(created_at__gte=d30)
n_new = new.count()
p('Onboardingni ko\'rgan', pct(new.filter(has_seen_onboarding=True).count(), n_new))
p('>=1 test yakunlagan', pct(new.filter(attempts__is_completed=True).distinct().count(), n_new))
p('>=3 test yakunlagan', pct(new.annotate(n=Count('attempts', filter=Q(attempts__is_completed=True))).filter(n__gte=3).count(), n_new))
p('Learning loop boshlagan', pct(DailyLearningLoop.objects.filter(user__profile__in=new).values('user').distinct().count(), n_new))
p('Maqsad fani tanlangan', pct(new.exclude(target_subject=None).count(), n_new))
for row in SignupSource.objects.filter(created_at__gte=d30).values('source').annotate(n=Count('id')).order_by('-n')[:8]:
    p(f'  manba: {row["source"]}', row['n'])
for row in students.values('exam_track').annotate(n=Count('id')).order_by('-n')[:6]:
    p(f'  exam_track: {row["exam_track"] or "-"}', row['n'])

print('\n=== FOYDALANISH (oxirgi 30 kun) ===')
att = Attempt.objects.filter(completed_at__gte=d30, is_completed=True, profile__role='student')
p('Yakunlangan testlar', att.count())
p('Test yechgan o\'quvchilar', att.values('profile').distinct().count())
for row in att.values('test__subject__name').annotate(n=Count('id')).order_by('-n')[:7]:
    p(f'  fan: {row["test__subject__name"]}', row['n'])
p('Premium (mock) testdagi urinishlar', att.filter(test__is_premium=True).count())
p('Learning loop sikllari', DailyLearningLoop.objects.filter(created_at__gte=d30).count())
p('Loop sandig\'i olingan', DailyLearningLoop.objects.filter(created_at__gte=d30, is_chest_claimed=True).count())
b = Battle.objects.filter(created_at__gte=d30)
p('Battle: jami / botga qarshi', f'{b.count()} / {b.filter(is_vs_bot=True).count()}')
p('Revision deck: faol / o\'zlashtirilgan', f'{RevisionItem.objects.filter(mastered=False).count()} / {RevisionItem.objects.filter(mastered=True).count()}')

print('\n=== MONETIZATSIYA ===')
ap = Payment.objects.filter(status='approved', profile__role='student')
p('Tasdiqlangan to\'lovlar (jami)', ap.count())
p('Tushum jami, so\'m', int(ap.aggregate(s=Sum('amount'))['s'] or 0))
p('Tasdiqlangan, oxirgi 30 kun', ap.filter(created_at__gte=d30).count())
p('Tushum, oxirgi 30 kun, so\'m', int(ap.filter(created_at__gte=d30).aggregate(s=Sum('amount'))['s'] or 0))
payers = ap.values('profile').annotate(n=Count('id'))
p('Noyob to\'lovchilar', payers.count())
p('Takroriy to\'lovchilar (>=2)', payers.filter(n__gte=2).count())
for row in ap.values('plan__plan_type').annotate(n=Count('id'), s=Sum('amount')).order_by('-n'):
    p(f'  tarif turi: {row["plan__plan_type"]}', f'{row["n"]} ta, {int(row["s"] or 0)} so\'m')
for row in Payment.objects.filter(created_at__gte=d30).values('status').annotate(n=Count('id')):
    p(f'  30 kun status: {row["status"]}', row['n'])
p('Hozir premium faol', students.filter(is_premium=True).count())
p('Tangaga premium mock ochganlar', students.filter(premium_mock_test_unlocked=True).count())
for row in ProductEvent.objects.filter(created_at__gte=d30).values('name').annotate(u=Count('profile', distinct=True)):
    p(f'  voronka {row["name"]} (noyob)', row['u'])

print('\n=== KONTENT ===')
q = Question.objects.filter(is_archived=False)
p('Faol savollar', q.count())
for row in q.values('subject__name').annotate(n=Count('id')).order_by('-n'):
    p(f'  {row["subject__name"]}', row['n'])
p('Tushuntirishsiz savollar', q.filter(explanation='').count())
p('Test to\'plamlari (jami / premium)', f'{TestSet.objects.count()} / {TestSet.objects.filter(is_premium=True).count()}')
p('"Demo savol" qoldiqlari', Question.objects.filter(body__icontains='Demo savol').count())
