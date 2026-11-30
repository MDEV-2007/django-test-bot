"""Super admin uchun o'sish metrikalari: faollik, qaytish va monetizatsiya voronkasi.

Faqat o'quvchilar hisoblanadi (o'qituvchi va adminlar statistikani buzmasin). Qaytish
(retention) faqat faollik yozila boshlagan kundan keyin qo'shilgan kogortalar uchun
ko'rsatiladi — undan oldingi kogortalarda ma'lumot yo'q, nol emas.
"""
from datetime import timedelta

from django.db.models import Count, Q, Sum
from django.utils import timezone

from accounts.models import Profile
from premium.models import Payment

from .models import DailyActivity, ProductEvent, SignupSource

FUNNEL_WINDOW_DAYS = 30
COHORT_WEEKS = 8  # D30 ko'rinishi uchun kamida 5 hafta kerak
SOURCE_WINDOW_DAYS = 90


def _students():
    return Profile.objects.filter(role='student')


def _activity():
    return DailyActivity.objects.filter(profile__role='student')


def activity_summary(today):
    act = _activity()
    series_rows = dict(
        act.filter(date__gt=today - timedelta(days=30)).values('date')
        .annotate(n=Count('id')).values_list('date', 'n')
    )
    series = [{'date': (today - timedelta(days=i)).isoformat(),
               'dau': series_rows.get(today - timedelta(days=i), 0)} for i in range(29, -1, -1)]
    return {
        'dau': act.filter(date=today).count(),
        'wau': act.filter(date__gt=today - timedelta(days=7)).values('profile').distinct().count(),
        'mau': act.filter(date__gt=today - timedelta(days=30)).values('profile').distinct().count(),
        'series': series,
    }


def retention_cohorts(today, tracking_since):
    """Haftalik kogortalar: shu haftada ro'yxatdan o'tganlarning qanchasi 1-, 7- va 30-kuni
    qaytib keldi. Hali o'sha kun kelmagan kogortaning qiymati `None`."""
    if tracking_since is None:
        return []
    cohorts = []
    for w in range(COHORT_WEEKS - 1, -1, -1):
        start = today - timedelta(days=today.weekday() + 7 * w)
        end = start + timedelta(days=7)
        if end <= tracking_since:
            continue
        members = {
            p.id: timezone.localtime(p.created_at).date()
            for p in _students().filter(created_at__date__gte=max(start, tracking_since),
                                        created_at__date__lt=end).only('id', 'created_at')
        }
        if not members:
            cohorts.append({'week_start': start.isoformat(), 'size': 0, 'd1': None, 'd7': None, 'd30': None})
            continue
        active = set(DailyActivity.objects.filter(profile_id__in=members.keys())
                     .values_list('profile_id', 'date'))

        def rate(offset):
            eligible = [pid for pid, joined in members.items() if joined + timedelta(days=offset) < today]
            if not eligible:
                return None
            back = sum(1 for pid in eligible if (pid, members[pid] + timedelta(days=offset)) in active)
            return round(back / len(eligible) * 100, 1)

        cohorts.append({'week_start': start.isoformat(), 'size': len(members), 'd1': rate(1), 'd7': rate(7),
                        'd30': rate(30)})
    return cohorts


def activation_funnel(now):
    """Oxirgi 30 kunda ro'yxatdan o'tgan o'quvchilar: qanchasi qaysi qadamga yetdi (noyob o'quvchi).
    "2-kuni qaytdi" — ro'yxatdan keyingi kunda faol bo'lgan (faqat 1 kun o'tganlar uchun)."""
    from learning_loop.models import DailyLearningLoop
    from tests_app.models import Attempt

    since = now - timedelta(days=FUNNEL_WINDOW_DAYS)
    new = _students().filter(created_at__gte=since)
    ids = list(new.values_list('id', flat=True))
    done = (Attempt.objects.filter(profile_id__in=ids, is_completed=True).values('profile')
            .annotate(n=Count('id')))
    tests_1 = sum(1 for r in done if r['n'] >= 1)
    tests_3 = sum(1 for r in done if r['n'] >= 3)
    loop_started = (DailyLearningLoop.objects.filter(user__profile__id__in=ids)
                    .exclude(current_stage=DailyLearningLoop.STAGE_1_WARMUP)
                    .values('user').distinct().count())
    today = timezone.localdate()
    joined = {p.id: timezone.localtime(p.created_at).date() for p in new.only('id', 'created_at')}
    eligible = {pid for pid, d in joined.items() if d + timedelta(days=1) < today}
    active = set(DailyActivity.objects.filter(profile_id__in=eligible).values_list('profile_id', 'date'))
    returned = sum(1 for pid in eligible if (pid, joined[pid] + timedelta(days=1)) in active)
    steps = [
        ('signup', "Ro'yxatdan o'tdi", len(ids)),
        ('onboarding', "Onboardingni ko'rdi", new.filter(has_seen_onboarding=True).count()),
        ('first_test', '1 ta test yakunladi', tests_1),
        ('loop_started', "Loopda sprintga o'tdi", loop_started),
        ('three_tests', '3+ test yakunladi', tests_3),
    ]
    return {
        'window_days': FUNNEL_WINDOW_DAYS,
        'steps': [{'key': k, 'label': label, 'users': n} for k, label, n in steps],
        'day2_return': {'eligible': len(eligible), 'returned': returned},
    }


def monetization_funnel(now):
    since = now - timedelta(days=FUNNEL_WINDOW_DAYS)

    def uniq_event(name):
        return (ProductEvent.objects.filter(name=name, created_at__gte=since, profile__role='student')
                .values('profile').distinct().count())

    pays = Payment.objects.filter(created_at__gte=since, profile__role='student')
    steps = [
        ('paywall_view', "Paywall ko'rdi", uniq_event('paywall_view')),
        ('premium_view', "Tariflar sahifasini ochdi", uniq_event('premium_view')),
        ('checkout_view', "To'lov sahifasini ochdi", uniq_event('checkout_view')),
        ('payment_created', "To'lovni boshladi", pays.values('profile').distinct().count()),
        ('payment_submitted', "Chek yubordi",
         pays.exclude(status='awaiting_screenshot').values('profile').distinct().count()),
        ('payment_approved', "To'lov tasdiqlandi",
         pays.filter(status='approved').values('profile').distinct().count()),
    ]
    revenue = (Payment.objects.filter(status='approved', reviewed_at__gte=since)
               .aggregate(s=Sum('amount'))['s'] or 0)
    paying_now = _students().filter(is_premium=True).filter(
        Q(premium_expires_at__isnull=True) | Q(premium_expires_at__gt=now)).count()
    return {
        'window_days': FUNNEL_WINDOW_DAYS,
        'steps': [{'key': k, 'label': label, 'users': n} for k, label, n in steps],
        'revenue': str(revenue),
        'paying_now': paying_now,
        'parent_invoices_sent': ProductEvent.objects.filter(name='parent_invoice_sent', created_at__gte=since).count(),
    }


def source_funnel(now):
    """Manba bo'yicha: ro'yxatdan o'tdi → faollashdi (≥1 test tugatdi) → 7 kunda faol →
    to'ladi (tasdiqlangan to'lov). So'nggi 90 kunda ro'yxatdan o'tgan o'quvchilar."""
    from tests_app.models import Attempt

    since = now - timedelta(days=SOURCE_WINDOW_DAYS)
    rows = list(SignupSource.objects.filter(created_at__gte=since, profile__role='student')
                .values_list('source', 'profile_id'))
    if not rows:
        return []
    pids = {pid for _, pid in rows}
    activated = set(Attempt.objects.filter(profile_id__in=pids, is_completed=True)
                    .values_list('profile_id', flat=True))
    active_7d = set(_students().filter(id__in=pids, last_seen_at__gte=now - timedelta(days=7))
                    .values_list('id', flat=True))
    paid = set(Payment.objects.filter(profile_id__in=pids, status='approved').values_list('profile_id', flat=True))

    by_source = {}
    for source, pid in rows:
        by_source.setdefault(source, set()).add(pid)
    out = []
    for source, members in by_source.items():
        out.append({
            'source': source,
            'signups': len(members),
            'activated': len(members & activated),
            'active_7d': len(members & active_7d),
            'paid': len(members & paid),
        })
    return sorted(out, key=lambda r: (-r['signups'], r['source']))


LOOP_STEPS = [
    ('created', "Sikl yaratilgan (dashboard ochilganda avtomatik)"),
    ('opened', "Loop oynasi ochilgan"),
    ('warmup_continue', "Shpargalkadan sprintga o'tilgan"),
    ('sprint_started', "Sprintda >=1 javob"),
    ('sprint_done', "Sprint tugatilgan"),
    ('cleanup_entered', "Xatolar bosqichiga kirgan"),
    ('cleanup_done', "Xatolar bosqichi tugatilgan"),
    ('arena_entered', "Arenaga kirgan"),
    ('arena_started', "Arenada >=1 javob"),
    ('completed', "Sikl yakunlangan"),
    ('rewarded', "Mukofot berilgan"),
]


def loop_funnel(now):
    """Learning loop voronkasi: har qadamda sikllar va noyob o'quvchilar soni.

    Faqat `loop_open` hodisasi yozila boshlagan kundan keyin yaratilgan sikllar olinadi — undan oldin
    "oyna ochildi" qadami yo'q va voronka buziladi. Bosqichlar `current_stage` dan (qator ichida
    faqat oldinga siljiydi) va serverda yozilgan javoblardan olinadi."""
    from learning_loop.models import DailyLearningLoop as L
    from sprint.models import QuizSessionAnswer

    first_open = (ProductEvent.objects.filter(name='loop_open').order_by('created_at')
                  .values_list('created_at', flat=True).first())
    if first_open is None:
        return {'tracking_since': None, 'steps': [], 'exits': []}
    # Sikl dashboardda oyna ochilishidan oldin yaratiladi — kun boshidan olinadi.
    tracking_day = timezone.localtime(first_open).replace(hour=0, minute=0, second=0, microsecond=0)
    since = max(tracking_day, now - timedelta(days=FUNNEL_WINDOW_DAYS))
    order = [L.STAGE_1_WARMUP, L.STAGE_2_SPRINT, L.STAGE_3_CLEANUP, L.STAGE_4_ARENA, L.STAGE_5_COMPLETED]
    rows = list(L.objects.filter(created_at__gte=since, user__profile__role='student').values(
        'id', 'user_id', 'current_stage', 'session_mistakes_ids', 'is_chest_claimed',
        'sprint_session_id', 'arena_session_id'))
    loop_ids = [r['id'] for r in rows]
    events = {}
    for name, loop_id in (ProductEvent.objects.filter(name__in=['loop_open', 'loop_warmup_continue'],
                                                      props__loop_id__in=loop_ids)
                          .values_list('name', 'props__loop_id')):
        events.setdefault(loop_id, set()).add(name)
    sessions = {r['sprint_session_id'] for r in rows} | {r['arena_session_id'] for r in rows}
    sessions.discard(None)
    answered = set(QuizSessionAnswer.objects.filter(session_id__in=sessions)
                   .values_list('session_id', flat=True).distinct())

    def reached(r):
        i = order.index(r['current_stage'])
        mistakes = bool(r['session_mistakes_ids'])
        return {
            'created': True,
            'opened': 'loop_open' in events.get(r['id'], ()),
            'warmup_continue': i >= 1,
            'sprint_started': r['sprint_session_id'] in answered,
            'sprint_done': i >= 2,
            'cleanup_entered': i >= 2 and mistakes,
            'cleanup_done': i >= 3 and mistakes,
            'arena_entered': i >= 3,
            'arena_started': r['arena_session_id'] in answered,
            'completed': i >= 4,
            'rewarded': r['is_chest_claimed'],
        }

    flags = [(r['user_id'], reached(r)) for r in rows]
    steps = []
    for key, label in LOOP_STEPS:
        hits = [uid for uid, f in flags if f[key]]
        steps.append({'key': key, 'label': label, 'cycles': len(hits), 'users': len(set(hits))})
    exits = list(ProductEvent.objects.filter(name='loop_exit', props__loop_id__in=loop_ids)
                 .values('props__stage').annotate(n=Count('id')).order_by('-n'))
    return {
        'tracking_since': since.isoformat(),
        'steps': steps,
        'exits': [{'stage': e['props__stage'], 'count': e['n']} for e in exits],
    }


def growth_metrics():
    now = timezone.now()
    today = timezone.localdate()
    tracking_since = DailyActivity.objects.order_by('date').values_list('date', flat=True).first()
    return {
        'generated_at': now.isoformat(),
        'tracking_since': tracking_since.isoformat() if tracking_since else None,
        'students_total': _students().count(),
        'activity': activity_summary(today),
        'retention': retention_cohorts(today, tracking_since),
        'monetization': monetization_funnel(now),
        'loop': loop_funnel(now),
        'activation': activation_funnel(now),
        'sources': source_funnel(now),
        'source_window_days': SOURCE_WINDOW_DAYS,
    }
