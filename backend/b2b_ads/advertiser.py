"""Ads Manager (ads.ilmildizi.uz) uchun advertiser qatlami: ruxsat, egalik va lid maxfiyligi.

Advertiser = `core.EducationCenter.owner`. Kabinetga kirish uchun markaz statusi
`approved` bo'lishi shart. Har bir queryset shu markazga cheklanadi — boshqa
advertiserning obyekti so'ralsa 404 qaytadi (mavjudligi ham oshkor bo'lmaydi).
"""
from __future__ import annotations

import logging

from rest_framework.permissions import BasePermission

logger = logging.getLogger(__name__)


def center_for(user):
    """Foydalanuvchiga tegishli markaz (status qanday bo'lishidan qat'i nazar) yoki None:
    o'zi egasi bo'lgan markaz, bo'lmasa jamoa a'zosi bo'lgan markaz."""
    if not getattr(user, 'is_authenticated', False):
        return None
    from core.models import EducationCenter
    owned = EducationCenter.objects.filter(owner=user).order_by('id').first()
    if owned:
        return owned
    from b2b_ads.models import AdTeamMember
    member = AdTeamMember.objects.select_related('center').filter(user=user).first()
    return member.center if member else None


def role_for(user, center):
    """'owner' | 'manager' | 'viewer' | None."""
    if center is None or not getattr(user, 'is_authenticated', False):
        return None
    if center.owner_id == user.id:
        return 'owner'
    from b2b_ads.models import AdTeamMember
    return AdTeamMember.objects.filter(user=user, center=center).values_list('role', flat=True).first()


class IsApprovedAdvertiser(BasePermission):
    """Faqat tasdiqlangan markaz egasi. `request.ad_center` ga markazni qo'yib qo'yadi."""
    message = "Reklama kabinetiga kirish uchun markazingiz tasdiqlangan bo'lishi kerak."

    def has_permission(self, request, view):
        center = center_for(request.user)
        if center is None or not center.is_approved:
            return False
        request.ad_center = center
        request.ad_role = role_for(request.user, center)
        # Kuzatuvchi hech narsani o'zgartira olmaydi (serverda, menyu yashirishga ishonilmaydi).
        if request.ad_role == 'viewer' and request.method not in ('GET', 'HEAD', 'OPTIONS'):
            self.message = "Kuzatuvchi roli faqat ko'rish huquqiga ega."
            return False
        return True


def owner_only(request):
    """Billing, profil va jamoa — faqat markaz egasi. None yoki 403 Response."""
    if getattr(request, 'ad_role', None) == 'owner':
        return None
    from rest_framework.response import Response
    return Response({'error': "Bu amal faqat markaz egasi uchun."}, status=403)


def audit(user, action, model_name, object_id, object_repr, changes=None):
    """Advertiser amallari uchun audit yozuvi (Super Admin audit jurnalida ko'rinadi)."""
    from panel.models import AuditLog
    try:
        AuditLog.objects.create(
            user=user if getattr(user, 'is_authenticated', False) else None,
            action=action, model_name=model_name, object_id=str(object_id),
            object_repr=str(object_repr)[:300], changes=changes or {},
        )
    except Exception:
        logger.exception("AuditLog yozilmadi: %s %s", model_name, object_id)


# ─── Lid maxfiyligi ────────────────────────────────────────────────────────────

def lead_pii_allowed(lead) -> bool:
    """Telefon, Telegram va to'liq ism faqat o'quvchi aniq rozilik bergan va
    18+ / ota-ona roziligini tasdiqlagan lidlarda ko'rsatiladi."""
    return bool(lead.consent_at) and bool(lead.guardian_confirmed)


def mask_phone(phone: str) -> str:
    digits = ''.join(ch for ch in (phone or '') if ch.isdigit())
    if len(digits) < 4:
        return '***'
    return f"+{digits[:3]} ** *** ** {digits[-2:]}"


def mask_name(name: str) -> str:
    parts = [p for p in (name or '').split() if p]
    if not parts:
        return '—'
    return ' '.join(p[0] + '***' for p in parts)


def lead_row(lead, detail=False, mask=False) -> dict:
    """Advertiserga ko'rsatiladigan lid. O'quvchining ichki identifikatorlari (profil id,
    username) HECH QACHON qaytarilmaydi."""
    # mask=True — kuzatuvchi roli: rozilik bo'lsa ham ism/telefon ko'rinmaydi.
    allowed = lead_pii_allowed(lead) and not mask
    row = {
        'id': lead.id,
        'campaign_id': lead.campaign_id,
        'campaign_title': lead.campaign.title if lead.campaign else '',
        'full_name': lead.full_name if allowed else mask_name(lead.full_name),
        'phone_number': lead.phone_number if allowed else mask_phone(lead.phone_number),
        'telegram_username': (lead.telegram_username or '') if allowed else '',
        'pii_visible': allowed,
        'status': lead.status,
        'created_at': lead.created_at.isoformat(),
        'status_changed_at': lead.status_changed_at.isoformat() if lead.status_changed_at else None,
    }
    if detail:
        row.update({
            'weakest_topics': lead.weakest_topics if allowed else '',
            'predicted_dtm_score': lead.predicted_dtm_score if allowed else '',
            'consent_at': lead.consent_at.isoformat() if lead.consent_at else None,
            'guardian_confirmed': lead.guardian_confirmed,
            'note': lead.note,
            **_billing_state(lead),
        })
    return row


def _billing_state(lead) -> dict:
    """Lid uchun pul yechilganmi va e'tiroz holati (faqat detail ko'rinishida — ro'yxatda N+1 yo'q)."""
    from b2b_ads.billing import lead_charge
    tx = lead_charge(lead)
    dispute = getattr(lead, 'dispute', None) if hasattr(lead, 'dispute') else None
    return {
        'billed': bool(tx and not tx.refunded),
        'charged_amount': str(-tx.amount) if tx else None,
        'dispute': {'status': dispute.status, 'reason': dispute.reason, 'admin_note': dispute.admin_note}
        if dispute else None,
    }
