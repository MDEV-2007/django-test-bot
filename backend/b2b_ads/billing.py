"""Ads billing (bizness.md 8.8-8.11): versiyalangan narx, hamyon, atomik yechish, refund.

Asosiy qoidalar:
- Kampaniyada BITTA billing modeli (cpm/cpc/cpl). Bitta hodisa faqat o'z modeli
  bo'yicha pul yechadi — impression CPC kampaniyadan, lid CPM kampaniyadan pul olmaydi.
- Yechish bitta tranzaksiyada: hamyon va kampaniya qatorlari qulflanadi, budjet,
  kunlik limit va balans tekshiriladi. Parallel so'rovlar balansni manfiy qila olmaydi
  (shartli tekshiruv + CheckConstraint).
- Har bir yechish `idempotency_key` bilan: bitta hodisa ikki marta pul olmaydi.
- Narxlar kodda yo'q: `AdPricing` qatorlari admin tomonidan kiritiladi.
"""
import logging
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from .models import AdDeposit, AdPricing, AdWallet, AdWalletTransaction, EduCenterCampaign

logger = logging.getLogger(__name__)
EVENT_MODEL = {'impression': 'cpm', 'click': 'cpc', 'lead': 'cpl'}
FLAG_FOR_MODEL = {'cpm': 'ads_cpm_enabled', 'cpc': 'ads_cpc_enabled', 'cpl': 'ads_cpl_enabled'}


class BillingError(Exception):
    pass


def _flag(key):
    from premium.entitlements import flag_enabled
    return flag_enabled(key)


def _audit(user, action, obj, changes):
    from premium.entitlements import _audit as audit
    audit(user, action, obj, changes)


def wallet_for(center):
    wallet, _ = AdWallet.objects.get_or_create(center=center)
    return wallet


def unit_charge(campaign):
    """Bitta billable hodisa narxi. CPM — 1000 ko'rsatish narxining 1/1000 qismi."""
    if not campaign.billing_model or campaign.unit_price is None:
        return Decimal('0')
    price = Decimal(campaign.unit_price)
    return price / Decimal('1000') if campaign.billing_model == 'cpm' else price


def current_pricing(model, region=''):
    """Eng aniq faol narx: hudud bo'yicha bo'lsa — o'sha, aks holda umumiy."""
    now = timezone.now()
    qs = AdPricing.objects.filter(billing_model=model, is_active=True, valid_from__lte=now)
    if region:
        specific = qs.filter(region__iexact=region).order_by('-valid_from', '-id').first()
        if specific:
            return specific
    return qs.filter(region='').order_by('-valid_from', '-id').first()


def pricing_table():
    rows = []
    for model, flag in FLAG_FOR_MODEL.items():
        if not _flag(flag):
            continue
        p = current_pricing(model)
        if p:
            rows.append({'billing_model': model, 'price': str(p.price),
                         'min_campaign_budget': str(p.min_campaign_budget), 'pricing_id': p.pk})
    return rows


def configure_campaign_billing(campaign, model, budget_total, daily_budget=None):
    """Qoralama/rad etilgan kampaniya uchun billing modelini va budjetni o'rnatadi.
    Narx shu paytdagi versiyadan snapshot qilinadi. model='' — billingsiz (lid limiti)."""
    if campaign.review_status not in ('draft', 'rejected'):
        raise BillingError("Billingni faqat qoralama yoki rad etilgan kampaniyada o'zgartirish mumkin.")
    if not model:
        campaign.billing_model, campaign.pricing, campaign.unit_price = '', None, None
        campaign.budget_total = campaign.daily_budget = None
        return campaign
    if model not in FLAG_FOR_MODEL:
        raise BillingError("Billing modeli: cpm, cpc yoki cpl.")
    if not _flag(FLAG_FOR_MODEL[model]):
        raise BillingError(f"{model.upper()} billing hozircha yoqilmagan.")
    pricing = current_pricing(model, campaign.target_region if campaign.target_region != 'ALL' else '')
    if pricing is None:
        raise BillingError(f"{model.upper()} narxi admin tomonidan sozlanmagan.")
    try:
        budget = Decimal(str(budget_total))
        daily = Decimal(str(daily_budget)) if daily_budget not in (None, '') else None
    except Exception:
        raise BillingError("Budjet summasi noto'g'ri.")
    if budget <= 0 or budget < pricing.min_campaign_budget:
        raise BillingError(f"Minimal kampaniya budjeti: {pricing.min_campaign_budget} so'm.")
    if daily is not None and (daily <= 0 or daily > budget):
        raise BillingError("Kunlik limit musbat va umumiy budjetdan oshmasligi kerak.")
    campaign.billing_model, campaign.pricing, campaign.unit_price = model, pricing, pricing.price
    campaign.budget_total, campaign.daily_budget = budget, daily
    return campaign


def is_self_traffic(campaign, user_id):
    """Markaz egasi yoki staff/superadmin o'z kampaniyasini ko'rsa/bossa — billable emas
    (bizness.md 14.3 self-click). Hodisa statistikada qoladi, faqat pul yechilmaydi."""
    from django.contrib.auth.models import User
    if campaign.center_id and campaign.center.owner_id == user_id:
        return True
    from .models import AdTeamMember
    if campaign.center_id and AdTeamMember.objects.filter(center_id=campaign.center_id, user_id=user_id).exists():
        return True
    return User.objects.filter(pk=user_id).filter(Q(is_staff=True) | Q(is_superuser=True)
                                                  | Q(profile__role='superadmin')).exists()


def charge(campaign, event, key, actor=None):
    """Billable hodisa uchun pul yechadi. Qaytaradi: yechildimi. Yechilmasa (model mos
    emas, budjet/balans yetmaydi, takroriy kalit) — False, xato ko'tarilmaydi."""
    if EVENT_MODEL.get(event) != campaign.billing_model or not campaign.center_id:
        return False
    amount = unit_charge(campaign)
    if amount <= 0:
        return False
    today = timezone.localdate()
    try:
        with transaction.atomic():
            wallet = AdWallet.objects.select_for_update().filter(center_id=campaign.center_id).first()
            c = EduCenterCampaign.objects.select_for_update().get(pk=campaign.pk)
            if wallet is None or wallet.balance < amount:
                return False
            if c.budget_total is not None and c.budget_spent + amount > c.budget_total:
                return False
            spent_today = c.spent_today if c.spent_day == today else Decimal('0')
            if c.daily_budget is not None and spent_today + amount > c.daily_budget:
                return False
            wallet.balance -= amount
            wallet.save(update_fields=['balance', 'updated_at'])
            c.budget_spent += amount
            c.spent_day, c.spent_today = today, spent_today + amount
            c.save(update_fields=['budget_spent', 'spent_day', 'spent_today'])
            AdWalletTransaction.objects.create(
                wallet=wallet, campaign=c, kind='charge', billable_event=event, amount=-amount,
                balance_after=wallet.balance, idempotency_key=key, actor=actor)
    except IntegrityError:
        return False  # shu hodisa allaqachon to'langan
    return True


def approve_deposit(deposit, actor, note=''):
    with transaction.atomic():
        d = AdDeposit.objects.select_for_update().get(pk=deposit.pk)
        if d.status != 'pending':
            return d
        d.status, d.reviewed_by, d.reviewed_at, d.admin_note = 'approved', actor, timezone.now(), note[:255]
        d.save(update_fields=['status', 'reviewed_by', 'reviewed_at', 'admin_note'])
        wallet_for(d.center)
        wallet = AdWallet.objects.select_for_update().get(center=d.center)
        wallet.balance += d.amount
        wallet.save(update_fields=['balance', 'updated_at'])
        AdWalletTransaction.objects.create(
            wallet=wallet, kind='deposit', amount=d.amount, balance_after=wallet.balance,
            idempotency_key=f'deposit:{d.pk}', actor=actor, note=f"Deposit #{d.pk}")
    _audit(actor, 'update', d, {'status': 'approved', 'amount': str(d.amount)})
    return d


def reject_deposit(deposit, actor, note):
    if not note.strip():
        raise BillingError("Rad etish sababi majburiy.")
    updated = AdDeposit.objects.filter(pk=deposit.pk, status='pending').update(
        status='rejected', reviewed_by=actor, reviewed_at=timezone.now(), admin_note=note[:255])
    if updated:
        _audit(actor, 'update', deposit, {'status': 'rejected', 'note': note[:255]})
    deposit.refresh_from_db()
    return deposit


def refund_charge(tx, actor, note):
    """Admin: noto'g'ri/bot hodisa uchun yechilgan pulni qaytaradi (alohida ledger yozuvi)."""
    if not note.strip():
        raise BillingError("Qaytarish sababi majburiy.")
    with transaction.atomic():
        t = AdWalletTransaction.objects.select_for_update().get(pk=tx.pk)
        if t.kind != 'charge' or t.refunded:
            raise BillingError("Bu yozuv qaytarib bo'lmaydi.")
        amount = -t.amount
        wallet = AdWallet.objects.select_for_update().get(pk=t.wallet_id)
        wallet.balance += amount
        wallet.save(update_fields=['balance', 'updated_at'])
        if t.campaign_id:
            c = EduCenterCampaign.objects.select_for_update().get(pk=t.campaign_id)
            c.budget_spent = max(Decimal('0'), c.budget_spent - amount)
            if c.spent_day == timezone.localdate() and t.created_at.date() == c.spent_day:
                c.spent_today = max(Decimal('0'), c.spent_today - amount)
            c.save(update_fields=['budget_spent', 'spent_today'])
        t.refunded = True
        t.save(update_fields=['refunded'])
        AdWalletTransaction.objects.create(
            wallet=wallet, campaign_id=t.campaign_id, kind='refund', billable_event=t.billable_event,
            amount=amount, balance_after=wallet.balance, idempotency_key=f'refund:{t.pk}', actor=actor,
            note=note[:255])
    _audit(actor, 'update', t, {'refunded': True, 'note': note[:255]})


def adjust_wallet(center, amount, actor, note):
    """Admin tuzatishi (+/-). Balans manfiy bo'lmaydi."""
    amount = Decimal(str(amount))
    if amount == 0 or not note.strip():
        raise BillingError("Summa va sabab majburiy.")
    with transaction.atomic():
        wallet_for(center)
        wallet = AdWallet.objects.select_for_update().get(center=center)
        if wallet.balance + amount < 0:
            raise BillingError("Balans manfiy bo'lib qoladi.")
        wallet.balance += amount
        wallet.save(update_fields=['balance', 'updated_at'])
        tx = AdWalletTransaction.objects.create(
            wallet=wallet, kind='adjustment', amount=amount, balance_after=wallet.balance,
            idempotency_key=f'adjust:{wallet.pk}:{timezone.now().timestamp()}', actor=actor, note=note[:255])
    _audit(actor, 'create', tx, {'amount': str(amount), 'note': note[:255]})
    return tx


# ── Metrikalar ────────────────────────────────────────────────────────────

def _div(num, den, scale=1):
    if not den:
        return None
    return str((Decimal(num) * scale / Decimal(den)).quantize(Decimal('0.01')))


def billing_metrics(campaign):
    """Faqat ledger va hodisalardan. Billingsiz kampaniyada pul metrikalari None (N/A)."""
    from .models import AdEvent
    reach = AdEvent.objects.filter(campaign=campaign, event='impression').values('user').distinct().count()
    impressions = campaign.impressions_count or 0
    out = {'reach': reach, 'avg_frequency': _div(impressions, reach) if reach else None}
    if not campaign.billing_model:
        out.update({'billing_model': '', 'spend': None, 'remaining_budget': None,
                    'cpm': None, 'cpc': None, 'cpl': None})
        return out
    billed = (AdWalletTransaction.objects.filter(campaign=campaign, kind='charge', refunded=False)
              .values('billable_event').annotate(n=Count('id')))
    counts = {r['billable_event']: r['n'] for r in billed}
    spend = Decimal(campaign.budget_spent)
    valid_leads = campaign.leads.exclude(status__in=['INVALID', 'DUPLICATE']).count()
    out.update({
        'billing_model': campaign.billing_model,
        'unit_price': str(campaign.unit_price),
        'spend': str(spend.quantize(Decimal('0.01'))),
        'budget_total': str(campaign.budget_total) if campaign.budget_total is not None else None,
        'remaining_budget': (str((campaign.budget_total - spend).quantize(Decimal('0.01')))
                             if campaign.budget_total is not None else None),
        'billable_impressions': counts.get('impression', 0),
        'billable_clicks': counts.get('click', 0),
        'billable_leads': counts.get('lead', 0),
        'valid_leads': valid_leads,
        'cpm': _div(spend, counts.get('impression', 0), 1000),
        'cpc': _div(spend, counts.get('click', 0)),
        'cpl': _div(spend, valid_leads),
    })
    return out


def wallet_summary(center):
    wallet = wallet_for(center)
    return {
        'balance': str(Decimal(wallet.balance).quantize(Decimal('0.01'))),
        'transactions': [{
            'id': t.pk, 'kind': t.kind, 'event': t.billable_event, 'campaign_id': t.campaign_id,
            'amount': str(Decimal(t.amount).quantize(Decimal('0.0001'))),
            'balance_after': str(Decimal(t.balance_after).quantize(Decimal('0.01'))),
            'refunded': t.refunded, 'note': t.note, 'created_at': t.created_at.isoformat(),
        } for t in wallet.transactions.all()[:100]],
        'deposits': [{
            'id': d.pk, 'amount': str(d.amount), 'status': d.status, 'admin_note': d.admin_note,
            'created_at': d.created_at.isoformat(),
        } for d in center.ad_deposits.all()[:50]],
        # 8.10: advertiser har kunlik xarajatni tekshira oladi.
        'daily_spend': [
            {'day': r['day'].isoformat(), 'spend': str((-(r['s'] or 0)).quantize(Decimal('0.01')))}
            for r in (wallet.transactions.filter(kind='charge').annotate(day=TruncDate('created_at'))
                      .values('day').annotate(s=Sum('amount')).order_by('-day')[:30])
        ],
    }


def deliverable_q():
    """live_campaigns() uchun: billing kampaniyasi budjeti va balansi bor bo'lsagina."""
    from django.db.models import Case, DecimalField, F, Value, When
    today = timezone.localdate()
    # Haqiqiy hodisa narxi: CPM — unit_price/1000, boshqalari — unit_price to'liq.
    # Balans shu narxdan kam bo'lsa kampaniya ko'rsatilmaydi (avval balance>0 edi —
    # 1 UZS balans bilan 5000 UZS'lik reklama bepul ko'rsatilardi).
    min_charge = Case(
        When(billing_model='cpm', unit_price__isnull=False,
             then=F('unit_price') / Value(1000)),
        When(unit_price__isnull=False, then=F('unit_price')),
        default=Value(0),
        output_field=DecimalField(),
    )
    return (Q(billing_model='') | (
        Q(center__ad_wallet__balance__gte=min_charge)
        & (Q(budget_total__isnull=True) | Q(budget_spent__lt=F('budget_total')))
        & (Q(daily_budget__isnull=True) | ~Q(spent_day=today) | Q(spent_today__lt=F('daily_budget')))
    ))


# ── Lid e'tirozlari (dispute) ──────────────────────────────────────────────

DISPUTE_WINDOW_DAYS = 14


def lead_charge(lead):
    return AdWalletTransaction.objects.filter(idempotency_key=f'lead:{lead.pk}', kind='charge').first()


def open_dispute(lead, user, reason):
    """Faqat pul yechilgan, qaytarilmagan va DISPUTE_WINDOW_DAYS ichidagi lid uchun, bir marta."""
    from datetime import timedelta
    from .models import LeadDispute
    reason = (reason or '').strip()
    if len(reason) < 5:
        raise BillingError("Sababni batafsil yozing (kamida 5 belgi).")
    tx = lead_charge(lead)
    if tx is None or tx.refunded:
        raise BillingError("Bu lid uchun pul yechilmagan — e'tiroz kerak emas.")
    if timezone.now() - lead.created_at > timedelta(days=DISPUTE_WINDOW_DAYS):
        raise BillingError(f"E'tiroz muddati ({DISPUTE_WINDOW_DAYS} kun) o'tgan.")
    try:
        with transaction.atomic():
            d = LeadDispute.objects.create(lead=lead, center=lead.campaign.center, reason=reason[:500],
                                           created_by=user)
    except IntegrityError:
        raise BillingError("Bu lid bo'yicha e'tiroz allaqachon yuborilgan.")
    _audit(user, 'create', d, {'lead': lead.pk, 'reason': reason[:500]})
    return d


def resolve_dispute(dispute, actor, accept, note=''):
    """accept=True — pul qaytariladi (refund ledger yozuvi) va lid INVALID bo'ladi."""
    from .models import LeadDispute, StudentLeadSubmission
    if not accept and not note.strip():
        raise BillingError("Rad etish sababi majburiy.")
    with transaction.atomic():
        d = LeadDispute.objects.select_for_update().get(pk=dispute.pk)
        if d.status != 'open':
            return d
        if accept:
            tx = lead_charge(d.lead)
            if tx is not None and not tx.refunded:
                refund_charge(tx, actor, f"Lid e'tirozi #{d.pk}: {note or d.reason}"[:255])
            StudentLeadSubmission.objects.filter(pk=d.lead_id).update(status='INVALID', status_changed_at=timezone.now())
        d.status = 'accepted' if accept else 'rejected'
        d.admin_note, d.resolved_by, d.resolved_at = note[:255], actor, timezone.now()
        d.save(update_fields=['status', 'admin_note', 'resolved_by', 'resolved_at'])
    _audit(actor, 'update', d, {'status': d.status, 'note': note[:255]})
    return d


# ── Fraud monitoring (bizness.md 14.3, 8.15) ───────────────────────────────

FRAUD_CTR_LIMIT = 30.0
FRAUD_INVALID_CLICK_LIMIT = 20.0


def fraud_report(days=7):
    """Kampaniya kesimida shubhali signallar. Faqat agregat — o'quvchi identifikatori yo'q."""
    from datetime import timedelta
    from django.db.models import Exists, OuterRef
    from .models import AdEvent, LeadDispute
    since_day = timezone.localdate() - timedelta(days=days)
    events = AdEvent.objects.filter(day__gte=since_day)
    imp = AdEvent.objects.filter(campaign_id=OuterRef('campaign_id'), user_id=OuterRef('user_id'),
                                 day=OuterRef('day'), event='impression')
    invalid_clicks = (events.filter(event='click').annotate(has_imp=Exists(imp)).filter(has_imp=False)
                      .values('campaign_id').annotate(n=Count('id')))
    invalid = {r['campaign_id']: r['n'] for r in invalid_clicks}
    rows = []
    stats = events.values('campaign_id').annotate(
        imps=Count('id', filter=Q(event='impression')), clicks=Count('id', filter=Q(event='click')))
    titles = dict(EduCenterCampaign.objects.filter(pk__in=[s['campaign_id'] for s in stats])
                  .values_list('pk', 'title'))
    since_dt = timezone.now() - timedelta(days=days)
    refunds = dict(AdWalletTransaction.objects.filter(kind='refund', created_at__gte=since_dt)
                   .values('campaign_id').annotate(n=Count('id')).values_list('campaign_id', 'n'))
    for s in stats:
        ctr = round(s['clicks'] / s['imps'] * 100, 1) if s['imps'] else None
        inv = invalid.get(s['campaign_id'], 0)
        inv_share = round(inv / s['clicks'] * 100, 1) if s['clicks'] else None
        flags = []
        if ctr is not None and ctr > FRAUD_CTR_LIMIT:
            flags.append('high_ctr')
        if inv_share is not None and inv_share > FRAUD_INVALID_CLICK_LIMIT:
            flags.append('clicks_without_impression')
        rows.append({'campaign_id': s['campaign_id'], 'title': titles.get(s['campaign_id'], ''),
                     'impressions': s['imps'], 'clicks': s['clicks'], 'ctr': ctr,
                     'invalid_clicks': inv, 'invalid_click_share': inv_share,
                     'refunds': refunds.get(s['campaign_id'], 0), 'flags': flags})
    rows.sort(key=lambda r: (-len(r['flags']), -(r['invalid_clicks'])))
    return {
        'window_days': days,
        'thresholds': {'ctr': FRAUD_CTR_LIMIT, 'invalid_click_share': FRAUD_INVALID_CLICK_LIMIT},
        'campaigns': rows,
        'open_disputes': LeadDispute.objects.filter(status='open').count(),
    }
