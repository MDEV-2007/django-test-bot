from django.db import models
from django.utils import timezone
from accounts.models import Profile


class EduCenterCampaign(models.Model):
    center_name = models.CharField(max_length=200, help_text="O'quv markaz nomi (Registon, Cambridge LC, va hk.)")
    logo = models.URLField(max_length=500, blank=True, help_text="O'quv markaz logotipi URL manzili")
    title = models.CharField(max_length=255, help_text="Sarlavha (masalan: Tarix va Ona tili intensiv kursi)")
    description = models.TextField(blank=True, help_text="Qisqa tavsif yoki shartlar")
    offer_badge = models.CharField(max_length=100, default="1-dars BEPUL + 20% chegirma", help_text="Aksiya nishoni")
    target_subject = models.CharField(max_length=100, default="Tarix", help_text="Maqsadli fan (Tarix, Ona tili, Ingliz tili va h.k.)")
    target_region = models.CharField(max_length=100, default="Toshkent", help_text="Hudud (Toshkent, Farg'ona, Samarqand yoki Onlayn)")
    max_score_threshold = models.IntegerField(default=65, help_text="Shu foizdan past olgan o'quvchilarga ko'rsatilsin")
    rating = models.FloatField(default=4.9, help_text="Reyting balli (masalan: 4.9)")
    story_video_url = models.URLField(max_length=500, blank=True, help_text="Promo Story uchun video/media URL")
    telegram_webhook_or_chat_id = models.CharField(max_length=100, blank=True, help_text="O'quv markaz Telegram Chat ID yoki guruhi")
    is_active = models.BooleanField(default=True, db_index=True)
    impressions_count = models.IntegerField(default=0, help_text="Reklama haqiqatan ko'rsatilgan (foydalanuvchi/kun bo'yicha takrorsiz)")
    clicks_count = models.IntegerField(default=0, help_text="CTA bosilgan (foydalanuvchi/kun bo'yicha takrorsiz)")
    # Lifecycle: is_active=False — to'xtatilgan; starts_at kelajakda — rejalashtirilgan;
    # ends_at o'tgan — tugagan; max_leads to'lgan — byudjet (lid limiti) tugagan.
    starts_at = models.DateTimeField(null=True, blank=True, help_text="Boshlanish vaqti (bo'sh — darhol)")
    ends_at = models.DateTimeField(null=True, blank=True, help_text="Tugash vaqti (bo'sh — muddatsiz)")
    max_leads = models.PositiveIntegerField(null=True, blank=True,
                                            help_text="Lid limiti (byudjet). Bo'sh — cheklanmagan")
    created_at = models.DateTimeField(auto_now_add=True)

    # --- Ads Manager ---------------------------------------------------------------
    # Egasi: tasdiqlangan advertiser markazi. Bo'sh — Super Admin yaratgan eski
    # kampaniya (faqat /panel/ boshqaradi).
    center = models.ForeignKey(
        'core.EducationCenter', on_delete=models.PROTECT, null=True, blank=True,
        related_name='ad_campaigns',
    )
    REVIEW_CHOICES = [
        ('draft', 'Qoralama'),
        ('pending_review', "Ko'rib chiqilmoqda"),
        ('approved', 'Tasdiqlangan'),
        ('rejected', 'Rad etilgan'),
    ]
    # Moderatsiya. Mavjud (SA yaratgan) kampaniyalar migratsiyada `approved` bo'ladi —
    # jonli feed o'zgarmaydi. Advertiser kampaniyasi SA tasdiqlamaguncha ko'rsatilmaydi.
    review_status = models.CharField(max_length=20, choices=REVIEW_CHOICES, default='approved', db_index=True)
    review_note = models.TextField(blank=True, help_text="Rad etish sababi (advertiserga ko'rinadi)")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    OBJECTIVE_CHOICES = [
        ('leads', "Lid yig'ish"),
        ('course', "Kursni targ'ib qilish"),
        ('center', "Markazni targ'ib qilish"),
        ('event', 'Tadbir'),
        ('other', 'Boshqa'),
    ]
    objective = models.CharField(max_length=20, choices=OBJECTIVE_CHOICES, default='leads')
    banner_url = models.CharField(max_length=500, blank=True, help_text="Reklama banneri (yuklangan fayl manzili)")
    cta_text = models.CharField(max_length=60, blank=True, help_text="Tugma matni")
    # Advertiser kampaniyani butunlay yakunlagan (qayta yoqib bo'lmaydi). O'chirish o'rniga —
    # lidlar va statistika saqlanadi.
    ended_manually_at = models.DateTimeField(null=True, blank=True)

    # ── Pul billing (bizness.md 8.8-8.10). billing_model bo'sh — eski "lid limiti" rejimi
    # (Super Admin kampaniyalari va billingdan oldingi kampaniyalar), pul yechilmaydi.
    BILLING_CHOICES = [('', "Billingsiz (lid limiti)"), ('cpm', 'CPM'), ('cpc', 'CPC'), ('cpl', 'CPL')]
    billing_model = models.CharField(max_length=3, choices=BILLING_CHOICES, blank=True, default='')
    pricing = models.ForeignKey('b2b_ads.AdPricing', on_delete=models.PROTECT, null=True, blank=True,
                                related_name='campaigns', help_text="Yuborilgan paytdagi narx versiyasi")
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True,
                                     help_text="Snapshot: CPM uchun 1000 ko'rsatish narxi, CPC/CPL uchun bitta hodisa")
    budget_total = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    daily_budget = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    budget_spent = models.DecimalField(max_digits=16, decimal_places=4, default=0)
    spent_day = models.DateField(null=True, blank=True)
    spent_today = models.DecimalField(max_digits=16, decimal_places=4, default=0)
    updated_at = models.DateTimeField(auto_now=True, null=True)

    class Meta:
        verbose_name = "O'quv Markaz Kampaniyasi"
        verbose_name_plural = "O'quv Markaz Kampaniyalari"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.center_name} - {self.target_subject} (<{self.max_score_threshold}%)"

    def lifecycle_status(self, leads_count=None, now=None):
        """'draft' | 'pending_review' | 'rejected' | 'ended' | 'paused' | 'scheduled' |
        'exhausted' | 'active'. Har biri alohida — biri ikkinchisiga qo'shib yuborilmaydi."""
        from django.utils import timezone as tz
        now = now or tz.now()
        if self.review_status in ('draft', 'pending_review', 'rejected'):
            return self.review_status
        if self.ended_manually_at:
            return 'ended'
        if not self.is_active:
            return 'paused'
        if self.starts_at and self.starts_at > now:
            return 'scheduled'
        if self.ends_at and self.ends_at <= now:
            return 'ended'
        if self.max_leads is not None:
            count = leads_count if leads_count is not None else self.leads.count()
            if count >= self.max_leads:
                return 'exhausted'
        if self.billing_model and self.budget_total is not None and self.budget_spent >= self.budget_total:
            return 'exhausted'
        return 'active'


class StudentLeadSubmission(models.Model):
    student_profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='b2b_lead_submissions')
    campaign = models.ForeignKey(EduCenterCampaign, on_delete=models.SET_NULL, null=True, blank=True, related_name='leads')
    full_name = models.CharField(max_length=200)
    phone_number = models.CharField(max_length=50)
    telegram_username = models.CharField(max_length=100, blank=True)
    predicted_dtm_score = models.CharField(max_length=50, blank=True, default="165.4")
    weakest_topics = models.TextField(blank=True, help_text="O'quvchining eng ko'p xato qilgan 3 ta mavzusi")
    status = models.CharField(
        max_length=30,
        default='NEW',
        choices=[
            ('NEW', 'Yangi'),
            ('CONTACTED', "Bog'lanildi"),
            ('ENROLLED', "Ro'yxatdan o'tdi"),
            ('REJECTED', 'Rad etildi'),
            ('INVALID', "Noto'g'ri lid"),
            ('DUPLICATE', 'Takroriy lid'),
        ],
        db_index=True,
    )
    coins_rewarded = models.IntegerField(default=50)
    # Advertiser CRM: ichki izoh va oxirgi status o'zgarishi vaqti.
    note = models.TextField(blank=True)
    status_changed_at = models.DateTimeField(null=True, blank=True)
    # O'quvchi telefon va ma'lumotlarini markazga uzatishga aniq rozilik bergan vaqt.
    consent_at = models.DateTimeField(null=True, blank=True)
    # Profilda yosh yo'q: o'quvchi "18 yoshdan kattaman yoki ota-onam/vasiyim roziligi bor"
    # deb aniq tasdiqlaydi (voyaga yetmaganlar telefoni markazga shunchaki uzatilmasin).
    guardian_confirmed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "O'quvchi Lidi"
        verbose_name_plural = "O'quvchi Lidlari"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.full_name} ({self.phone_number}) -> {self.campaign.center_name if self.campaign else 'B2B'}"


class AdEvent(models.Model):
    """Reklama ko'rsatilishi / bosilishi — bitta foydalanuvchi + kampaniya + hodisa + kun
    uchun BITTA qator (DB darajasidagi UniqueConstraint).

    Nega counter yetarli emas: `impressions_count`/`clicks_count` faqat umrbod jami —
    sana oralig'i, trend, unique reach va audit uchun vaqt qatori kerak; ilgari dedup faqat
    Redis keshida edi (kesh tozalansa qayta sanalardi). Counter'lar orqaga moslik uchun
    saqlanadi va faqat yangi qator yaratilganda oshiriladi."""
    EVENT_CHOICES = [('impression', 'Impression'), ('click', 'Click')]

    campaign = models.ForeignKey(EduCenterCampaign, on_delete=models.CASCADE, related_name='events')
    user = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='ad_events')
    event = models.CharField(max_length=12, choices=EVENT_CHOICES)
    day = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['campaign', 'user', 'event', 'day'], name='uniq_ad_event_per_day'),
        ]
        indexes = [models.Index(fields=['campaign', 'event', 'day'])]


class AdCreative(models.Model):
    """Advertiser yuklagan rasm/video. Fayl MEDIA storage'da (bazada faqat yo'l), egasi —
    markaz: boshqa advertiser uni ko'ra ham, kampaniyasiga ulay ham olmaydi."""
    KIND_CHOICES = [('image', 'Rasm'), ('video', 'Video')]

    center = models.ForeignKey('core.EducationCenter', on_delete=models.CASCADE, related_name='creatives')
    kind = models.CharField(max_length=10, choices=KIND_CHOICES)
    file = models.FileField(upload_to='ads/creatives/%Y/%m/')
    original_name = models.CharField(max_length=200, blank=True)
    size_bytes = models.PositiveIntegerField(default=0)
    width = models.PositiveIntegerField(null=True, blank=True)
    height = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']


def existing_lead(profile, campaign):
    """O'quvchining shu markazga avval yuborgan lidi (bo'lmasa None).

    Lid uchun tanga BIR MARTA beriladi: ilgari har POST yangi lid yaratib +50 tanga
    qo'shardi — skript bilan cheksiz tanga yig'ish va markazga bir xil lidni qayta-qayta
    yuborish mumkin edi."""
    if profile is None:
        return None
    return StudentLeadSubmission.objects.filter(student_profile=profile, campaign=campaign).first()


# ── Ads billing ─────────────────────────────────────────────────────────────

class AdPricing(models.Model):
    """Versiyalangan narx: qator yaratilgandan keyin o'zgartirilmaydi — yangi narx = yangi
    qator. Kampaniya yuborilganda shu qator va narx snapshot qilinadi, keyingi narx
    o'zgarishi ishlayotgan kampaniyaga ta'sir qilmaydi."""
    MODEL_CHOICES = [('cpm', 'CPM'), ('cpc', 'CPC'), ('cpl', 'CPL')]
    billing_model = models.CharField(max_length=3, choices=MODEL_CHOICES, db_index=True)
    price = models.DecimalField(max_digits=12, decimal_places=2,
                                help_text="CPM: 1000 ko'rsatish narxi; CPC: bitta bosish; CPL: bitta lid (so'm)")
    min_campaign_budget = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    region = models.CharField(max_length=100, blank=True, help_text="Bo'sh — barcha hududlar")
    valid_from = models.DateTimeField(default=timezone.now, db_index=True)
    is_active = models.BooleanField(default=True)
    note = models.CharField(max_length=255, blank=True, help_text="Masalan: promo, maxsus kelishuv")
    created_by = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-valid_from']
        verbose_name = "Reklama narxi (versiya)"
        verbose_name_plural = "Reklama narxlari (versiyalar)"

    def __str__(self):
        return f"{self.get_billing_model_display()} {self.price} so'm {self.region or '(hammasi)'} @ {self.valid_from:%Y-%m-%d}"


class AdWallet(models.Model):
    center = models.OneToOneField('core.EducationCenter', on_delete=models.PROTECT, related_name='ad_wallet')
    balance = models.DecimalField(max_digits=16, decimal_places=4, default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(balance__gte=0), name='ad_wallet_non_negative')]
        verbose_name = "Reklama hamyoni"
        verbose_name_plural = "Reklama hamyonlari"

    def __str__(self):
        return f"{self.center}: {self.balance:.2f}"


class AdWalletTransaction(models.Model):
    """O'zgarmas ledger. amount: + kirim (deposit/refund/adjustment), - chiqim (charge)."""
    KIND_CHOICES = [('deposit', "To'ldirish"), ('charge', 'Yechildi'), ('refund', 'Qaytarildi'),
                    ('adjustment', 'Tuzatish')]
    wallet = models.ForeignKey(AdWallet, on_delete=models.PROTECT, related_name='transactions')
    campaign = models.ForeignKey(EduCenterCampaign, on_delete=models.PROTECT, null=True, blank=True,
                                 related_name='wallet_transactions')
    kind = models.CharField(max_length=12, choices=KIND_CHOICES, db_index=True)
    billable_event = models.CharField(max_length=12, blank=True, help_text="impression / click / lead")
    amount = models.DecimalField(max_digits=16, decimal_places=4)
    balance_after = models.DecimalField(max_digits=16, decimal_places=4)
    idempotency_key = models.CharField(max_length=100, unique=True)
    refunded = models.BooleanField(default=False)
    actor = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['campaign', 'kind', 'billable_event'])]
        verbose_name = "Hamyon tranzaksiyasi"
        verbose_name_plural = "Hamyon tranzaksiyalari"


class AdDeposit(models.Model):
    """Karta orqali to'ldirish: advertiser chek yuklaydi, Super Admin tasdiqlaydi."""
    STATUS_CHOICES = [('pending', "Ko'rib chiqilmoqda"), ('approved', 'Tasdiqlandi'), ('rejected', 'Rad etildi')]
    center = models.ForeignKey('core.EducationCenter', on_delete=models.PROTECT, related_name='ad_deposits')
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    screenshot = models.ImageField(upload_to='ads/deposits/%Y/%m/')
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending', db_index=True)
    created_by = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, related_name='+')
    reviewed_by = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    reviewed_at = models.DateTimeField(null=True, blank=True)
    admin_note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Hamyon to'ldirish so'rovi"
        verbose_name_plural = "Hamyon to'ldirish so'rovlari"


class LeadDispute(models.Model):
    """Advertiser to'langan lidni "noto'g'ri" deb e'tiroz bildiradi (bizness.md 8.15 lead
    dispute). Pulni faqat Super Admin qaytaradi — advertiser o'zi qaytara olmaydi."""
    STATUS_CHOICES = [('open', "Ko'rib chiqilmoqda"), ('accepted', 'Qabul qilindi'), ('rejected', 'Rad etildi')]
    lead = models.OneToOneField(StudentLeadSubmission, on_delete=models.PROTECT, related_name='dispute')
    center = models.ForeignKey('core.EducationCenter', on_delete=models.PROTECT, related_name='lead_disputes')
    reason = models.CharField(max_length=500)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='open', db_index=True)
    admin_note = models.CharField(max_length=255, blank=True)
    created_by = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, related_name='+')
    resolved_by = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Lid e'tirozi"
        verbose_name_plural = "Lid e'tirozlari"


class AdTeamMember(models.Model):
    """Markaz xodimi (bizness.md 8.14). Egasi — `EducationCenter.owner`, bu jadvalda emas.
    manager — kampaniya va lidlar bilan ishlaydi; billing, profil va jamoa — faqat egasi.
    viewer  — faqat ko'radi; lidlarning ism/telefoni yashirin, eksport yo'q."""
    ROLE_CHOICES = [('manager', 'Menejer'), ('viewer', 'Kuzatuvchi')]
    center = models.ForeignKey('core.EducationCenter', on_delete=models.CASCADE, related_name='team_members')
    # Bir foydalanuvchi faqat bitta markaz jamoasida bo'ladi — center_for() noaniq bo'lmasin.
    user = models.OneToOneField('auth.User', on_delete=models.CASCADE, related_name='ad_team_membership')
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='viewer')
    invited_by = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']
        verbose_name = "Reklama jamoasi a'zosi"
        verbose_name_plural = "Reklama jamoasi a'zolari"
