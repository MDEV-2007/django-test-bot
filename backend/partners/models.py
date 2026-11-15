"""Ta'lim markazi hamkorlik dasturi (bizness.md 11.2, 12.3).

Markaz o'z havolasi (`P-XXXXXX`) orqali o'quvchi olib keladi; o'quvchi shu havola bilan
YANGI akkaunt ochsa, markazga bog'lanadi. O'quvchining keyingi pullik xaridlaridan markaz
admin tasdiqlagan foizda komissiya oladi. Komissiya borligi ro'yxatdan o'tish sahifasida
o'quvchiga ochiq aytiladi (`disclosure`) — yashirin referral to'lovi yo'q.
"""
from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class PartnerProgram(models.Model):
    STATUS_CHOICES = [('pending', 'Tasdiq kutilmoqda'), ('approved', 'Tasdiqlangan'),
                      ('suspended', "To'xtatilgan")]
    center = models.OneToOneField('core.EducationCenter', on_delete=models.PROTECT, related_name='partner_program')
    code = models.CharField(max_length=16, unique=True, db_index=True)
    commission_percent = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal('0'),
        validators=[MinValueValidator(Decimal('0')), MaxValueValidator(Decimal('50'))],
        help_text="Jalb qilingan o'quvchining pullik xaridlaridan markaz ulushi (%), admin tasdiqlaydi",
    )
    attribution_days = models.PositiveIntegerField(default=365, help_text="Ro'yxatdan o'tgandan keyin necha kun komissiya")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending', db_index=True)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='+')
    approved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Hamkorlik dasturi"
        verbose_name_plural = "Hamkorlik dasturlari"

    def __str__(self):
        return f"{self.center} ({self.code})"

    @property
    def disclosure(self):
        text = f"Siz «{self.center.name}» hamkorlik havolasi orqali ro'yxatdan o'tyapsiz."
        if self.commission_percent > 0:
            text += (f" Agar keyinchalik pullik xizmat sotib olsangiz, markaz IlmIldizi'dan "
                     f"{format(self.commission_percent.normalize(), 'f')}% komissiya oladi. Siz uchun narx o'zgarmaydi.")
        return text


class PartnerAttribution(models.Model):
    profile = models.OneToOneField('accounts.Profile', on_delete=models.CASCADE, related_name='partner_attribution')
    program = models.ForeignKey(PartnerProgram, on_delete=models.PROTECT, related_name='attributions')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Hamkor orqali kelgan o'quvchi"
        verbose_name_plural = "Hamkor orqali kelgan o'quvchilar"


class PartnerCommission(models.Model):
    STATUS_CHOICES = [('pending', 'Hisoblangan'), ('approved', 'Tasdiqlangan'), ('paid', "To'langan"),
                      ('void', 'Bekor qilingan')]
    program = models.ForeignKey(PartnerProgram, on_delete=models.PROTECT, related_name='commissions')
    # Bitta to'lov — bitta komissiya (takroriy approve ikkinchi komissiya yaratmaydi).
    payment = models.OneToOneField('premium.Payment', on_delete=models.PROTECT, related_name='partner_commission')
    base_amount = models.DecimalField(max_digits=12, decimal_places=2)
    percent = models.DecimalField(max_digits=5, decimal_places=2)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending', db_index=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='+')
    reviewed_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    payout_reference = models.CharField(max_length=100, blank=True)
    note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Hamkor komissiyasi"
        verbose_name_plural = "Hamkor komissiyalari"
