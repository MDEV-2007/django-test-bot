"""Super admin home page: a handful of KPIs for a period, each next to the period before it,
plus daily series for the same period. Students only, like the rest of analytics/growth.py.

Every count comes with what it was measured against (the previous period, the denominator), so
small numbers read honestly: 1 -> 2 is "+1", not "+100%"."""
from datetime import datetime, time, timedelta

from django.db.models import Count, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from accounts.models import Profile
from premium.models import Payment
from tests_app.models import Attempt

from .growth import activation_funnel
from .models import DailyActivity

ALLOWED_DAYS = (7, 30, 90)


def revenue_between(start, end):
    """Approved, non-zero payments, dated by approval. The one revenue rule for the panel home."""
    paid = Payment.objects.filter(status='approved', amount__gt=0, reviewed_at__gte=start, reviewed_at__lt=end)
    agg = paid.aggregate(s=Sum('amount'), payers=Count('profile', distinct=True))
    return int(agg['s'] or 0), agg['payers']


def _period(start, end):
    students = Profile.objects.filter(role='student')
    new_ids = list(students.filter(created_at__gte=start, created_at__lt=end).values_list('id', flat=True))
    activated = (Attempt.objects.filter(profile_id__in=new_ids, is_completed=True)
                 .values('profile').distinct().count()) if new_ids else 0
    revenue, payers = revenue_between(start, end)
    return {
        'active_learners': DailyActivity.objects.filter(
            profile__role='student', date__gte=timezone.localtime(start).date(),
            date__lt=timezone.localtime(end).date()).values('profile').distinct().count(),
        'new_students': len(new_ids),
        'completed_attempts': Attempt.objects.filter(
            profile__role='student', is_completed=True, completed_at__gte=start, completed_at__lt=end).count(),
        'activated': activated,
        'revenue': revenue,
        'payers': payers,
    }


def _daily(qs, field, start_date, days):
    rows = dict(qs.annotate(d=TruncDate(field)).values('d').annotate(n=Count('id')).values_list('d', 'n'))
    return [rows.get(start_date + timedelta(days=i), 0) for i in range(days)]


def overview(days):
    now = timezone.now()
    today = timezone.localdate()
    # Whole local days: the period ends at the start of tomorrow, so today counts.
    end = timezone.make_aware(datetime.combine(today + timedelta(days=1), time.min))
    start = end - timedelta(days=days)
    prev_start = start - timedelta(days=days)
    start_date = today - timedelta(days=days - 1)

    current = _period(start, end)
    previous = _period(prev_start, start)

    # DailyActivity already stores a date: one row per student per active day.
    act = dict(DailyActivity.objects.filter(profile__role='student', date__gte=start_date, date__lte=today)
               .values('date').annotate(n=Count('id')).values_list('date', 'n'))
    series = {
        'dates': [(start_date + timedelta(days=i)).isoformat() for i in range(days)],
        'active_learners': [act.get(start_date + timedelta(days=i), 0) for i in range(days)],
        'new_students': _daily(Profile.objects.filter(role='student', created_at__gte=start, created_at__lt=end),
                               'created_at', start_date, days),
        'completed_attempts': _daily(Attempt.objects.filter(profile__role='student', is_completed=True,
                                                            completed_at__gte=start, completed_at__lt=end),
                                     'completed_at', start_date, days),
    }

    return {
        'days': days,
        'generated_at': now.isoformat(),
        'current': current,
        'previous': previous,
        'series': series,
        'activation_funnel': activation_funnel(now),
    }
