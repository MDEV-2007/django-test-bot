"""Respublika Mock tadbirlari: tashkilotchi, komissiya, xarajatlar, refund va hisob-kitob
(bizness.md 7, 17 Phase 2). Imtihonning o'zi (savollar, vaqt, natija, reyting) avvalgidek
`tests_app.TestSet` + `MockRegistration` da qoladi; bu app faqat biznes/moliya qatlami.

Pul yo'nalishlari ledger'da alohida (7.7): `amount` doim musbat, `direction`
in = platformaga kirdi, out = platformadan chiqdi.
"""
from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

PERCENT = [MinValueValidator(Decimal('0')), MaxValueValidator(Decimal('100'))]


class MockOrganizer(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Tasdiq kutilmoqda'),
        ('approved', 'Tasdiqlangan'),
        ('suspended', "To'xtatilgan"),
    ]
    name = models.CharField(max_length=200)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='mock_organizers')
    contact_phone = models.CharField(max_length=30, blank=True)
    contract_ref = models.CharField(max_length=100, blank=True, help_text="Shartnoma raqami")
    default_share_percent = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal('0'), validators=PERCENT,
        help_text="Tashkilotchiga to'lanadigan ulush (sof tushumdan, %). Platforma qolganini oladi.",
    )
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending', db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']
        verbose_name = "Mock tashkilotchi"
        verbose_name_plural = "Mock tashkilotchilar"

    def __str__(self):
        return self.name


class MockEvent(models.Model):
    TYPE_CHOICES = [
        ('standard', 'Standard Mock'),
        ('republic', 'Respublika Mock'),
        ('special', 'Special Mock'),
        ('sponsored', 'Sponsored Mock'),
        ('invite_only', 'Free / Invite-only Mock'),
    ]
    STATUS_CHOICES = [('active', 'Faol'), ('cancelled', 'Bekor qilingan')]

    test = models.OneToOneField('tests_app.TestSet', on_delete=models.PROTECT, related_name='mock_event')
    event_type = models.CharField(max_length=12, choices=TYPE_CHOICES, default='republic', db_index=True)
    organizer = models.ForeignKey(MockOrganizer, on_delete=models.PROTECT, null=True, blank=True,
                                  related_name='events')
    share_percent = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True, validators=PERCENT,
        help_text="Shu tadbir uchun tashkilotchi ulushi. Bo'sh — tashkilotchining standart ulushi.",
    )
    # Sponsored Mock (bizness.md 11.1): homiy markaz va kelishilgan homiylik summasi.
    sponsor = models.ForeignKey('core.EducationCenter', on_delete=models.PROTECT, null=True, blank=True,
                                related_name='sponsored_mocks')
    sponsorship_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    share_approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                                          blank=True, related_name='+')
    share_approved_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='active', db_index=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Mock tadbir"
        verbose_name_plural = "Mock tadbirlar"

    def __str__(self):
        return f"{self.get_event_type_display()}: {self.test}"

    @property
    def effective_share_percent(self):
        if self.share_percent is not None:
            return self.share_percent
        return self.organizer.default_share_percent if self.organizer_id else Decimal('0')


class EventExpense(models.Model):
    KIND_CHOICES = [
        ('payment_fee', "To'lov komissiyasi"),
        ('marketing', 'Marketing'),
        ('support', 'Support'),
        ('content', 'Test tayyorlash'),
        ('tax', 'Soliq'),
        ('other', 'Boshqa'),
    ]
    event = models.ForeignKey(MockEvent, on_delete=models.CASCADE, related_name='expenses')
    kind = models.CharField(max_length=12, choices=KIND_CHOICES)
    amount = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal('0'))])
    note = models.CharField(max_length=255, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Tadbir xarajati"
        verbose_name_plural = "Tadbir xarajatlari"


class EventRefund(models.Model):
    """Pullik ishtirokchiga qaytariladigan summa. Pul qo'lda (karta orqali) qaytariladi,
    shuning uchun ikki bosqich: `pending` (qarz) -> `paid` (admin qaytardi)."""
    STATUS_CHOICES = [('pending', 'Qaytarilishi kerak'), ('paid', 'Qaytarildi')]
    event = models.ForeignKey(MockEvent, on_delete=models.CASCADE, related_name='refunds')
    registration = models.OneToOneField('tests_app.MockRegistration', on_delete=models.PROTECT,
                                        related_name='event_refund')
    payment = models.ForeignKey('premium.Payment', on_delete=models.PROTECT, related_name='event_refunds')
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending', db_index=True)
    reason = models.CharField(max_length=255, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    paid_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Tadbir refundi"
        verbose_name_plural = "Tadbir refundlari"


class OrganizerSettlement(models.Model):
    STATUS_CHOICES = [('draft', 'Hisoblangan'), ('approved', 'Tasdiqlangan'), ('paid', "To'langan")]
    event = models.OneToOneField(MockEvent, on_delete=models.PROTECT, related_name='settlement')
    organizer = models.ForeignKey(MockOrganizer, on_delete=models.PROTECT, related_name='settlements')
    gross_revenue = models.DecimalField(max_digits=14, decimal_places=2)
    refunds = models.DecimalField(max_digits=14, decimal_places=2)
    prize_costs = models.DecimalField(max_digits=14, decimal_places=2)
    expenses = models.DecimalField(max_digits=14, decimal_places=2)
    share_base = models.DecimalField(max_digits=14, decimal_places=2,
                                     help_text="Ulush hisoblanadigan summa: yalpi - refund - sovrin - xarajat")
    share_percent = models.DecimalField(max_digits=5, decimal_places=2)
    organizer_amount = models.DecimalField(max_digits=14, decimal_places=2)
    platform_amount = models.DecimalField(max_digits=14, decimal_places=2)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='draft', db_index=True)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='+')
    approved_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    payout_reference = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Tashkilotchi hisob-kitobi"
        verbose_name_plural = "Tashkilotchi hisob-kitoblari"


class EventLedgerEntry(models.Model):
    KIND_CHOICES = [
        ('entry_revenue', 'Kirish to\'lovi'),
        ('sponsorship', 'Homiylik tushumi'),
        ('refund', 'Refund'),
        ('prize_payout', "Sovrin to'lovi"),
        ('expense', 'Xarajat'),
        ('organizer_settlement', "Tashkilotchiga to'lov"),
        ('adjustment', 'Tuzatish'),
    ]
    DIRECTION_CHOICES = [('in', 'Kirim'), ('out', 'Chiqim')]
    event = models.ForeignKey(MockEvent, on_delete=models.PROTECT, related_name='ledger')
    kind = models.CharField(max_length=24, choices=KIND_CHOICES, db_index=True)
    direction = models.CharField(max_length=3, choices=DIRECTION_CHOICES)
    amount = models.DecimalField(max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal('0'))])
    # Takroriy chaqiruv (ikki marta approve, qayta bosilgan tugma) ikkinchi yozuv yaratmaydi.
    idempotency_key = models.CharField(max_length=80, unique=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                              related_name='+')
    note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Tadbir ledger yozuvi"
        verbose_name_plural = "Tadbir ledger yozuvlari"

    def __str__(self):
        sign = '+' if self.direction == 'in' else '-'
        return f"{self.get_kind_display()} {sign}{self.amount}"
