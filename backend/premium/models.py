from django.db import models
from django.utils import timezone
from accounts.models import Profile

class SubscriptionPlan(models.Model):
    PLAN_TYPE_CHOICES = [
        ('lessons', "Video/Audio darslar (oylik obuna)"),
        ('mock_test', "Mock test tizimi (bir martalik)"),
        ('pro_max', "PRO MAX (PRO + oylik Mock kreditlari)"),
    ]
    plan_type = models.CharField(max_length=20, choices=PLAN_TYPE_CHOICES, default='lessons')
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    duration_days = models.IntegerField(default=30, help_text="0 = muddatsiz (bir martalik xarid uchun)")
    features_list = models.TextField(blank=True, help_text="Har bir qatorda bitta xususiyat")
    monthly_mock_credits = models.PositiveSmallIntegerField(
        default=0,
        help_text="Har 30 kunlik davr uchun beriladigan standart Mock kreditlari (PRO MAX: 8). "
                  "Keyingi davrga o'tmaydi.",
    )
    is_active = models.BooleanField(default=True)
    order = models.IntegerField(default=0)

    class Meta:
        ordering = ['order', 'price']

    def __str__(self):
        return f"{self.name} - {self.price:.0f} so'm"

    @property
    def features(self):
        return [f.strip() for f in self.features_list.split('\n') if f.strip()]


class PromoCode(models.Model):
    DISCOUNT_TYPE_CHOICES = [
        ('percent', 'Foiz (%)'),
        ('fixed', "Qat'iy summa (so'm)"),
    ]
    code = models.CharField(max_length=50, unique=True, db_index=True)
    description = models.CharField(max_length=255, blank=True)
    discount_type = models.CharField(max_length=10, choices=DISCOUNT_TYPE_CHOICES, default='percent')
    discount_value = models.DecimalField(max_digits=10, decimal_places=2)
    plan = models.ForeignKey(SubscriptionPlan, on_delete=models.SET_NULL, null=True, blank=True, related_name='promocodes')
    max_uses = models.PositiveIntegerField(default=0, help_text="0 = cheksiz foydalanish")
    current_uses = models.PositiveIntegerField(default=0)
    valid_from = models.DateTimeField(default=timezone.now)
    valid_until = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        val = f"{self.discount_value:.0f}%" if self.discount_type == 'percent' else f"{self.discount_value:.0f} so'm"
        return f"{self.code} (-{val})"

    def is_valid(self) -> bool:
        if not self.is_active:
            return False
        now = timezone.now()
        if self.valid_from and now < self.valid_from:
            return False
        if self.valid_until and now > self.valid_until:
            return False
        if self.max_uses > 0 and self.current_uses >= self.max_uses:
            return False
        return True


class Payment(models.Model):
    STATUS_CHOICES = [
        ('awaiting_screenshot', "Skrinshot kutilmoqda"),
        ('pending', "Ko'rib chiqilmoqda"),
        ('approved', 'Tasdiqlandi'),
        ('rejected', 'Rad etildi'),
    ]
    SOURCE_CHOICES = [
        ('web', 'Web App'),
        ('bot', 'Telegram Bot'),
    ]
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='payments')
    plan = models.ForeignKey(SubscriptionPlan, on_delete=models.CASCADE)
    # Mock test tarifi BITTA testni ochadi: o'quvchi qaysi test kartasidan kelgan bo'lsa,
    # o'sha test shu yerda saqlanadi. Bo'sh bo'lsa (eski to'lovlar, bot orqali xarid) —
    # eski xulq saqlanadi va barcha mock testlar ochiladi.
    test = models.ForeignKey(
        'tests_app.TestSet', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='payments', help_text="Faqat mock test tarifi uchun: qaysi test sotib olindi",
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    promocode = models.ForeignKey(PromoCode, on_delete=models.SET_NULL, null=True, blank=True, related_name='payments')
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='awaiting_screenshot', db_index=True)
    source = models.CharField(max_length=10, choices=SOURCE_CHOICES, default='web')
    # classroom.Payment bilan bir xil: Click/Payme ulanganda provider shu yerga yoziladi.
    PROVIDER_CHOICES = [('card', "Karta o'tkazmasi"), ('click', 'Click'), ('payme', 'Payme')]
    provider = models.CharField(max_length=10, choices=PROVIDER_CHOICES, default='card')
    provider_transaction_id = models.CharField(
        max_length=100, blank=True,
        help_text="Chek / tranzaksiya raqami. Bir xil chek ikkinchi marta qabul qilinmaydi (rad etilgani bundan mustasno).",
    )
    screenshot = models.ImageField(upload_to='payment_screenshots/', null=True, blank=True)
    admin_note = models.TextField(blank=True)
    reviewed_by = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='reviewed_payments')
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            # bizness.md 14.3 duplicate payment: bitta chek — bitta to'lov.
            models.UniqueConstraint(
                fields=['provider', 'provider_transaction_id'],
                condition=~models.Q(provider_transaction_id='') & ~models.Q(status='rejected'),
                name='uniq_premium_provider_transaction',
            ),
        ]

    def __str__(self):
        return f"Payment {self.id}: {self.profile.user.username} - {self.plan.name} ({self.get_status_display()})"

    def apply_to_profile(self):
        """Grants the real access this payment paid for. Called once, on approval.

        Mock test tarifi: agar to'lov aniq bir testga bog'langan bo'lsa, faqat o'sha test
        ochiladi (global bayroq TEGILMAYDI) — kirish `unlocked_test_ids()` orqali shu
        to'lovning o'zidan kelib chiqadi. Test bog'lanmagan bo'lsa (eski to'lovlar va bot
        orqali xaridlar) eski xulq saqlanadi: barcha mock testlar ochiladi.
        """
        from django.db import transaction

        from accounts.models import Profile

        if self.plan.plan_type == 'mock_test' and self.test_id:
            from tests_app.models import MockRegistration
            now_ts = timezone.now()
            with transaction.atomic():
                updated = MockRegistration.objects.filter(
                    profile_id=self.profile_id,
                    test_id=self.test_id,
                ).exclude(status='DISQUALIFIED').update(
                    status='CONFIRMED',
                    confirmed_at=now_ts,
                    payment=self,
                )
                if not updated and self.test and getattr(self.test, 'is_live_mock', False):
                    u = self.profile.user
                    full_name = f"{u.first_name} {u.last_name}".strip() or u.username
                    MockRegistration.objects.get_or_create(
                        profile_id=self.profile_id,
                        test_id=self.test_id,
                        defaults={
                            'full_name': full_name,
                            'phone': getattr(self.profile, 'phone', '') or '',
                            'region': getattr(self.profile, 'region', '') or '',
                            'status': 'CONFIRMED',
                            'confirmed_at': now_ts,
                            'payment': self,
                        },
                    )
            # Single test unlocked and MockRegistration confirmed above
            from mockevents.services import record_entry_revenue
            from partners.services import record_commission
            record_entry_revenue(self)
            record_commission(self)
            return
        # Fresh, locked row: the cached self.profile may be stale, and a full save() of a
        # stale instance reverted concurrent coin/XP changes (audit ECON-003).
        with transaction.atomic():
            profile = Profile.objects.select_for_update().get(pk=self.profile_id)
            if self.plan.plan_type == 'mock_test':
                profile.premium_mock_test_unlocked = True
                profile.save(update_fields=['premium_mock_test_unlocked'])
            else:
                base = (profile.premium_expires_at
                        if profile.has_active_premium_lessons and profile.premium_expires_at else timezone.now())
                profile.is_premium = True
                profile.premium_expires_at = base + timezone.timedelta(days=self.plan.duration_days)
                profile.save(update_fields=['is_premium', 'premium_expires_at'])
                if self.plan.monthly_mock_credits:
                    from .entitlements import grant_mock_credits
                    # Kreditlar obuna davri bilan bir vaqtda boshlanadi: uzaytirishda yangi
                    # kreditlar eski davr tugagach ochiladi (non-rollover, ustma-ust emas).
                    grant_mock_credits(self, starts_at=base)
        self.profile = profile
        from partners.services import record_commission
        record_commission(self)
        from tests_app.models import MockRegistration
        MockRegistration.objects.filter(
            profile_id=self.profile_id,
            status='PENDING_PAYMENT',
        ).update(
            status='CONFIRMED',
            confirmed_at=timezone.now(),
            payment=self,
        )


def unlocked_test_ids(profile) -> set:
    """Shu o'quvchi alohida sotib olgan (tasdiqlangan) testlarning id'lari."""
    from tests_app.models import MockRegistration
    return set(MockRegistration.objects.filter(profile=profile, status='CONFIRMED').values_list('test_id', flat=True)) | set(
        Payment.objects
        .filter(profile=profile, status='approved', plan__plan_type='mock_test', test__isnull=False)
        .values_list('test_id', flat=True)
    ) | set(
        MockCreditRedemption.objects
        .filter(profile=profile, status=MockCreditRedemption.ACTIVE)
        .values_list('test_id', flat=True)
    )
    if False:
        return set(
        Payment.objects
        .filter(profile=profile, status='approved', plan__plan_type='mock_test', test__isnull=False)
        .values_list('test_id', flat=True)
    )


# ── PRO MAX Mock kreditlari ─────────────────────────────────────────────────
# Uchta jadval, uchta vazifa:
#   MockCreditPeriod      — 30 kunlik davr va undagi kreditlar soni (balans manbai).
#   MockCreditRedemption  — qaysi test qaysi kredit bilan ochilgani (o'quvchi+test unikal).
#   MockCreditTransaction — o'zgarmas ledger: har bir berish/sarflash/qaytarish yozuvi.
# Biznes qoidalari premium/entitlements.py da; bu yerda faqat ma'lumot shakli.

class MockCreditPeriod(models.Model):
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='mock_credit_periods')
    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name='mock_credit_periods')
    period_index = models.PositiveSmallIntegerField(default=0, help_text="To'lov ichidagi 30 kunlik davr tartibi")
    starts_at = models.DateTimeField(db_index=True)
    ends_at = models.DateTimeField(db_index=True)
    credits_total = models.PositiveSmallIntegerField()
    credits_used = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['starts_at']
        constraints = [
            # Bitta to'lov bitta davrni ikki marta bera olmaydi (takroriy approve/webhook).
            models.UniqueConstraint(fields=['payment', 'period_index'], name='uniq_credit_period_per_payment'),
            models.CheckConstraint(condition=models.Q(credits_used__lte=models.F('credits_total')),
                                   name='credit_used_lte_total'),
        ]
        verbose_name = "Mock kredit davri"
        verbose_name_plural = "Mock kredit davrlari"

    def __str__(self):
        return f"{self.profile_id}: {self.credits_used}/{self.credits_total} ({self.starts_at:%Y-%m-%d} - {self.ends_at:%Y-%m-%d})"

    @property
    def credits_left(self):
        return self.credits_total - self.credits_used


class MockCreditRedemption(models.Model):
    ACTIVE = 'active'
    REFUNDED = 'refunded'
    STATUS_CHOICES = [(ACTIVE, 'Ishlatilgan'), (REFUNDED, 'Qaytarilgan')]

    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='mock_credit_redemptions')
    test = models.ForeignKey('tests_app.TestSet', on_delete=models.PROTECT, related_name='mock_credit_redemptions')
    period = models.ForeignKey(MockCreditPeriod, on_delete=models.PROTECT, related_name='redemptions')
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=ACTIVE, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            # Parallel so'rovlar bitta test uchun ikkita kredit sarflay olmaydi.
            models.UniqueConstraint(fields=['profile', 'test'], name='uniq_credit_redemption_per_test'),
        ]
        verbose_name = "Mock kredit ishlatilishi"
        verbose_name_plural = "Mock kredit ishlatilishlari"

    def __str__(self):
        return f"{self.profile_id} -> test {self.test_id} ({self.status})"


class MockCreditTransaction(models.Model):
    KIND_CHOICES = [
        ('grant', 'Berildi'),
        ('consume', 'Sarflandi'),
        ('refund', 'Qaytarildi'),
    ]
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='mock_credit_transactions')
    period = models.ForeignKey(MockCreditPeriod, on_delete=models.PROTECT, related_name='transactions')
    redemption = models.ForeignKey(MockCreditRedemption, on_delete=models.PROTECT, null=True, blank=True,
                                   related_name='transactions')
    kind = models.CharField(max_length=10, choices=KIND_CHOICES)
    amount = models.SmallIntegerField(help_text="+ berildi/qaytarildi, - sarflandi")
    actor = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, blank=True,
                              related_name='mock_credit_actions')
    note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Mock kredit tranzaksiyasi"
        verbose_name_plural = "Mock kredit tranzaksiyalari"

    def __str__(self):
        return f"{self.get_kind_display()} {self.amount:+d} ({self.profile_id})"
