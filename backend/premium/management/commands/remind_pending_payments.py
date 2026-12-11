"""Ko'rib chiqilmagan to'lovlar haqida ops chatga eslatma (audit MO-01).

Real to'lovlar 3–8 kun kutib qolgan edi. Bu buyruq `pending` holatida `--minutes` dan
uzoq turgan to'lovlarni sanaydi va ops Telegram chatga bitta xabar yuboradi. Bir xil
holat uchun `--repeat-minutes` ichida qayta yubormaydi.

    python manage.py remind_pending_payments                # yuborish
    python manage.py remind_pending_payments --dry-run      # faqat ko'rsatish
"""
from datetime import timedelta

from django.core.cache import cache
from django.core.management.base import BaseCommand
from django.utils import timezone

DEDUP_KEY = 'ops:pending_payments_reminded'


class Command(BaseCommand):
    help = "Uzoq kutayotgan to'lovlar haqida ops chatga eslatma yuboradi."

    def add_arguments(self, parser):
        parser.add_argument('--minutes', type=int, default=15)
        parser.add_argument('--repeat-minutes', type=int, default=60)
        parser.add_argument('--dry-run', action='store_true')

    def handle(self, *args, minutes=15, repeat_minutes=60, dry_run=False, **opts):
        from config.ops_alerts import send_ops_message
        from premium.models import Payment

        now = timezone.now()
        late = Payment.objects.filter(status='pending', created_at__lte=now - timedelta(minutes=minutes))
        count = late.count()
        if not count:
            self.stdout.write("Kutayotgan to'lov yo'q.")
            return
        oldest = late.order_by('created_at').values_list('created_at', flat=True).first()
        hours = (now - oldest).total_seconds() / 3600
        text = (f"💳 {count} ta to'lov {minutes} daqiqadan ko'proq tekshiruv kutmoqda. "
                f"Eng eskisi: {hours:.1f} soat. Panel: /panel/payments")
        self.stdout.write(text)
        if dry_run:
            return
        if not cache.add(DEDUP_KEY, 1, repeat_minutes * 60):
            self.stdout.write("Yaqinda eslatilgan — o'tkazib yuborildi.")
            return
        if not send_ops_message(text):
            cache.delete(DEDUP_KEY)  # yuborilmadi — keyingi ishga tushishda qayta urinsin
