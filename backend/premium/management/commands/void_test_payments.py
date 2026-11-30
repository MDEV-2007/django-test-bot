"""Test to'lovlarni bekor qilish: pul hech qachon olinmagan to'lovlar.

Standart — faqat ko'rsatadi (hech narsa yozmaydi). `--apply` bilan bitta tranzaksiyada:
- o'quvchilarning rad etilmagan barcha to'lovlari `rejected` bo'ladi (izoh bilan);
- tasdiqlangan to'lov bergan kirish qaytariladi: Premium muddati, mock bayrog'i (tangaga
  sotib olinmagan bo'lsa), mock kredit davrlari, tasdiqlangan mock ro'yxatlari;
- hamkor komissiyasi `void`, mock tadbir ledger'iga qaytaruvchi `refund` yozuvi.

    python manage.py void_test_payments            # ko'rish
    python manage.py void_test_payments --apply    # bajarish
"""
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

NOTE = "Test to'lov — pul olinmagan (void_test_payments)"


class Command(BaseCommand):
    help = "O'quvchilarning test to'lovlarini rad etadi va ular bergan kirishni qaytaradi."

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true', help="O'zgarishlarni yozish (standart: faqat ko'rish).")

    def handle(self, *args, apply=False, **opts):
        from premium.models import Payment

        payments = list(Payment.objects.filter(profile__role='student').exclude(status='rejected')
                        .select_related('plan', 'profile__user', 'test').order_by('id'))
        if not payments:
            self.stdout.write("Bekor qilinadigan to'lov yo'q.")
            return
        for p in payments:
            self.stdout.write(f"#{p.pk:<6} {p.status:<20} {p.plan.plan_type:<10} {int(p.amount):>9} so'm  "
                              f"profil={p.profile_id} test={p.test_id or '-'}")
        approved = [p for p in payments if p.status == 'approved']
        self.stdout.write(f"Jami: {len(payments)} ta, shundan tasdiqlangan {len(approved)} ta "
                          f"({int(sum(p.amount for p in approved))} so'm).")
        if not apply:
            self.stdout.write(self.style.WARNING("Ko'rish rejimi: hech narsa o'zgarmadi. Bajarish: --apply"))
            return

        with transaction.atomic():
            for p in approved:
                self._revoke_access(p)
            now = timezone.now()
            for p in payments:
                p.status = 'rejected'
                p.admin_note = f"{p.admin_note}\n{NOTE}".strip()
                p.reviewed_at = p.reviewed_at or now
                p.save(update_fields=['status', 'admin_note', 'reviewed_at'])
        self.stdout.write(self.style.SUCCESS(f"{len(payments)} ta to'lov rad etildi, {len(approved)} tasining kirishi qaytarildi."))

    def _revoke_access(self, payment):
        from accounts.models import Profile
        from partners.models import PartnerCommission
        from premium.models import MockCreditPeriod
        from shop.models import InventoryItem
        from tests_app.models import MockRegistration

        now = timezone.now()
        profile = Profile.objects.select_for_update().get(pk=payment.profile_id)
        if payment.plan.plan_type == 'mock_test':
            bought_with_coins = InventoryItem.objects.filter(profile=profile, item__slug='premium_test_unlock').exists()
            if not payment.test_id and not bought_with_coins:
                profile.premium_mock_test_unlocked = False
                profile.save(update_fields=['premium_mock_test_unlocked'])
        else:
            profile.is_premium = False
            profile.premium_expires_at = None
            profile.save(update_fields=['is_premium', 'premium_expires_at'])
        MockCreditPeriod.objects.filter(payment=payment, ends_at__gt=now).update(ends_at=now)
        MockRegistration.objects.filter(payment=payment, status='CONFIRMED').update(status='CANCELLED')
        PartnerCommission.objects.filter(payment=payment).exclude(status='paid').update(status='void')
        if payment.test_id:
            from mockevents.services import _post, event_for_test
            event = event_for_test(payment.test)
            if event:
                _post(event, 'refund', 'out', payment.amount, f'void-test-payment:{payment.pk}', None, NOTE)
        self.stdout.write(f"  #{payment.pk}: kirish qaytarildi (profil {profile.pk}).")
