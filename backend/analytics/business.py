"""bizness.md 18 — biznes KPI. Har bir raqam bazadagi haqiqiy yozuvdan; manba bo'lmasa None
(UI "N/A"). `definitions` har bir KPI uchun manba va formulani aytadi (18-bo'lim talabi).
Oyna: oxirgi WINDOW_DAYS kun."""
from datetime import timedelta
from decimal import Decimal

from django.db.models import Avg, Count, F, Q, Sum
from django.utils import timezone

WINDOW_DAYS = 30
SUB_TYPES = ('lessons', 'pro_max')


def _ratio(num, den):
    return round(float(num) / float(den) * 100, 1) if den else None


def _money(v):
    return str(Decimal(v or 0).quantize(Decimal('0.01')))


def premium_kpis(now, since):
    from accounts.models import Profile
    from premium.models import MockCreditPeriod, Payment
    active = Profile.objects.filter(role='student', is_premium=True).filter(
        Q(premium_expires_at__isnull=True) | Q(premium_expires_at__gt=now))
    pro_max_ids = set(MockCreditPeriod.objects.filter(starts_at__lte=now, ends_at__gt=now)
                      .values_list('profile_id', flat=True))
    subs = Payment.objects.filter(status='approved', plan__plan_type__in=SUB_TYPES, amount__gt=0)
    recent = subs.filter(reviewed_at__gte=since)
    revenue = recent.aggregate(s=Sum('amount'))['s'] or 0
    payers = recent.values('profile').distinct().count()
    prev_payers = set(subs.filter(reviewed_at__gte=since - timedelta(days=WINDOW_DAYS), reviewed_at__lt=since)
                      .values_list('profile_id', flat=True))
    renewed = len(prev_payers & set(recent.values_list('profile_id', flat=True)))
    ended = MockCreditPeriod.objects.filter(ends_at__gte=since, ends_at__lte=now).aggregate(
        t=Sum('credits_total'), u=Sum('credits_used'))
    total_paying = Payment.objects.filter(status='approved', amount__gt=0, reviewed_at__gte=since)
    students = Profile.objects.filter(role='student').count()
    return {
        'active_pro': active.exclude(id__in=pro_max_ids).count(),
        'active_pro_max': len(pro_max_ids),
        'subscription_revenue_30d': _money(revenue),
        'arppu_30d': _money(Decimal(revenue) / payers) if payers else None,
        'renewal_rate': _ratio(renewed, len(prev_payers)),
        'churn_rate': (round(100 - _ratio(renewed, len(prev_payers)), 1) if prev_payers else None),
        'conversion_rate': _ratio(total_paying.values('profile').distinct().count(), students),
        'subscription_refunds': None,  # obuna refund oqimi yo'q
        'mock_credit_utilization': _ratio(ended['u'] or 0, ended['t'] or 0),
        'unused_credit_rate': (round(100 - _ratio(ended['u'] or 0, ended['t']), 1) if ended['t'] else None),
    }


def mock_kpis(now, since):
    from mockevents.models import EventExpense, EventLedgerEntry
    from premium.models import Payment
    from tests_app.models import Attempt, MockRegistration
    regs = MockRegistration.objects.filter(registered_at__gte=since)
    ledger = EventLedgerEntry.objects.filter(created_at__gte=since)

    def led(kind):
        return ledger.filter(kind=kind).aggregate(s=Sum('amount'))['s'] or 0

    inflow = ledger.filter(direction='in').aggregate(s=Sum('amount'))['s'] or 0
    outflow = ledger.filter(direction='out').aggregate(s=Sum('amount'))['s'] or 0
    mock_payers = (Payment.objects.filter(status='approved', plan__plan_type='mock_test', amount__gt=0)
                   .values('profile').annotate(n=Count('id')))
    attended = Attempt.objects.filter(test__is_live_mock=True, is_completed=True, started_at__gte=since)
    participants = attended.values('profile').distinct().count()
    earlier = set(Attempt.objects.filter(test__is_live_mock=True, is_completed=True, started_at__lt=since)
                  .values_list('profile_id', flat=True))
    returning = len(set(attended.values_list('profile_id', flat=True)) & earlier)
    return {
        'registrations': regs.count(),
        'paid_registrations': regs.filter(payment__status='approved', payment__amount__gt=0).count(),
        'attendance': participants,
        'gross_revenue': _money(led('entry_revenue') + led('sponsorship')),
        'net_revenue': _money(Decimal(inflow) - Decimal(outflow)),
        'prize_cost': _money(led('prize_payout')),
        'organizer_commission': _money(led('organizer_settlement')),
        'payment_fee': _money(EventExpense.objects.filter(kind='payment_fee', created_at__gte=since)
                              .aggregate(s=Sum('amount'))['s']),
        'participant_retention': _ratio(returning, participants),
        'repeat_purchase_rate': _ratio(mock_payers.filter(n__gte=2).count(), mock_payers.count()),
    }


def ads_kpis(now, since):
    from b2b_ads.models import AdEvent, AdWalletTransaction, EduCenterCampaign, StudentLeadSubmission
    from b2b_ads.services import live_campaigns
    live = live_campaigns()
    charges = AdWalletTransaction.objects.filter(kind='charge', created_at__gte=since)
    revenue = -(charges.filter(refunded=False).aggregate(s=Sum('amount'))['s'] or 0)
    events = AdEvent.objects.filter(created_at__gte=since)
    impressions = events.filter(event='impression').count()
    clicks = events.filter(event='click').count()
    leads = StudentLeadSubmission.objects.filter(created_at__gte=since, campaign__isnull=False)
    valid = leads.exclude(status__in=['INVALID', 'DUPLICATE']).count()
    billed = EduCenterCampaign.objects.exclude(billing_model='').filter(budget_total__gt=0)
    budget = billed.aggregate(t=Sum('budget_total'), s=Sum('budget_spent'))
    approval = (EduCenterCampaign.objects.filter(reviewed_at__gte=since, submitted_at__isnull=False)
                .annotate(d=F('reviewed_at') - F('submitted_at')).aggregate(a=Avg('d'))['a'])
    return {
        'active_advertisers': live.exclude(center__isnull=True).values('center').distinct().count(),
        'active_campaigns': live.count(),
        'gross_ad_revenue': _money(revenue),
        'impressions': impressions,
        'clicks': clicks,
        'ctr': _ratio(clicks, impressions),
        'leads': leads.count(),
        'valid_leads': valid,
        'cpl': _money(Decimal(revenue) / valid) if valid and revenue else None,
        'budget_utilization': _ratio(budget['s'] or 0, budget['t'] or 0),
        'avg_approval_hours': round(approval.total_seconds() / 3600, 1) if approval else None,
        'invalid_event_rate': _ratio(charges.filter(refunded=True).count(), charges.count()),
        'advertiser_retention': None,  # oylik advertiser kogortasi hali yig'ilmaydi
    }


def b2b_kpis(now, since):
    from b2b_ads.models import StudentLeadSubmission
    from partners.models import PartnerCommission, PartnerProgram
    comm = PartnerCommission.objects.filter(created_at__gte=since).exclude(status='void')
    leads = StudentLeadSubmission.objects.filter(created_at__gte=since, consent_at__isnull=False)
    n = leads.count()
    return {
        'active_partners': PartnerProgram.objects.filter(status='approved').count(),
        'partner_attributed_revenue': _money(comm.aggregate(s=Sum('base_amount'))['s']),
        'partner_commissions': _money(comm.aggregate(s=Sum('amount'))['s']),
        'leads_delivered': n,
        'valid_lead_rate': _ratio(leads.exclude(status__in=['INVALID', 'DUPLICATE']).count(), n),
        'enrollments_confirmed': leads.filter(status='ENROLLED').count(),
        'partner_renewal': None,  # hamkor shartnoma muddati modeli yo'q
    }


DEFINITIONS = {
    'active_pro_max': "Hozir faol Mock kredit davri bor o'quvchilar (premium.MockCreditPeriod).",
    'subscription_revenue_30d': "30 kunda tasdiqlangan PRO/PRO MAX to'lovlari yig'indisi (kassa usuli, MRR emas).",
    'renewal_rate': "Oldingi 30 kunda to'laganlardan shu 30 kunda yana to'laganlar ulushi.",
    'mock_credit_utilization': "30 kunda tugagan kredit davrlarida ishlatilgan / berilgan kreditlar.",
    'net_revenue': "Mock ledger: 30 kundagi barcha kirim minus barcha chiqim.",
    'gross_ad_revenue': "30 kunda yechilgan va qaytarilmagan reklama to'lovlari (AdWalletTransaction).",
    'invalid_event_rate': "30 kunda refund qilingan (noto'g'ri/bot) yechishlar ulushi.",
    'valid_lead_rate': "Rozilik bilan kelgan lidlardan INVALID/DUPLICATE bo'lmaganlar ulushi.",
}


def business_kpis():
    now = timezone.now()
    since = now - timedelta(days=WINDOW_DAYS)
    return {
        'generated_at': now.isoformat(),
        'window_days': WINDOW_DAYS,
        'premium': premium_kpis(now, since),
        'mock': mock_kpis(now, since),
        'ads': ads_kpis(now, since),
        'b2b': b2b_kpis(now, since),
        'definitions': DEFINITIONS,
    }
