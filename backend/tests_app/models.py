import re

from django.conf import settings
from django.db import models
from django_ckeditor_5.fields import CKEditor5Field
from accounts.models import Profile
from core.html_sanitize import sanitize_rich_html
from learning.models import Topic


class Subject(models.Model):
    """A school subject (Tarix, Matematika...). The platform is history-only today, but
    every TestSet now hangs off a Subject rather than being hard-coded to one, so adding a
    second subject later is just a new row here, not a schema change."""
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(unique=True)

    icon_name = models.CharField(max_length=50, default='book', help_text="Lucide ikonka nomi (masalan: book, calculator, flask-conical).")
    color = models.CharField(max_length=20, default='#2d6cff', help_text="Fan uchun asosiy rang (hex).")
    order = models.IntegerField(default=0)
    exam_category = models.CharField(
        max_length=50,
        default='MILLIY_RASCH',
        choices=[
            ('MILLIY_RASCH', 'Milliy Sertifikat & DTM Rasch'),
            ('LANGUAGE_MULTI_SKILL', 'Til va Xalqaro (IELTS/CEFR/TOPIK/SAT)'),
            ('TEACHER_ATTESTATION', 'O\'qituvchilar Attestatsiyasi (Toifa imtihoni)'),
        ],
        help_text="Fan yo'nalishi va baholash mexanizmi"
    )
    scoring_mode = models.CharField(
        max_length=50,
        default='standard',
        choices=[
            ('standard', 'Standart (0-100%)'),
            ('rasch_cefr', 'Rasch / CEFR (0-75+)'),
            ('attestation_100', 'Attestatsiya (50 savol, 100 ball)'),
        ]
    )

    class Meta:
        ordering = ['order', 'name']

    def __str__(self):
        return self.name


class SubjectScore(models.Model):
    """Per-subject XP for a profile, so the leaderboard can rank students within a subject
    (a historian and a mathematician shouldn't share one ranking). The global Profile.xp
    stays the overall progression; this is the subject-scoped slice, accumulated whenever a
    test belonging to that subject is completed."""
    profile = models.ForeignKey('accounts.Profile', on_delete=models.CASCADE, related_name='subject_scores')
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='scores')
    xp = models.IntegerField(default=0)

    class Meta:
        unique_together = ('profile', 'subject')
        ordering = ['-xp']
        # Speeds up the per-subject leaderboard ORDER BY at scale.
        indexes = [models.Index(fields=['subject', '-xp'], name='subjscore_subj_xp_idx')]

    def __str__(self):
        return f"{self.profile.user.username} — {self.subject.name}: {self.xp} XP"


class Question(models.Model):
    DIFFICULTY_CHOICES = [
        ('easy', 'Oson'),
        ('medium', 'O\'rta'),
        ('hard', 'Qiyin'),
    ]
    # Imtihon turi (fandan alohida: fan `subject` FK'da turadi). CEFR — ingliz tili
    # darajalari tizimi; darajalarning o'zi (A1...C2) `learning.Topic` sifatida
    # saqlanadi, shuning uchun yangi maydon kerak emas va analitikadagi mavzular
    # kesimi avtomatik ravishda "daraja bo'yicha o'zlashtirish"ga aylanadi.
    # `history` qiymati tarixiy sabab bilan shunday nomlangan (platforma faqat tarixdan
    # boshlangan), lekin u ASLIDA fan emas — "mavzulashtirilgan mashq testi" degani,
    # rasmiy imtihon formatidan farqli. Qiymatning o'zi o'zgartirilmaydi (bazadagi
    # yuzlab qator unga bog'langan), faqat KO'RINADIGAN nomi to'g'rilandi: ilgari u
    # "Tarix" deb chiqar edi va bu standart qiymat bo'lgani uchun biologiya yoki ona
    # tili testi ham katalogda "Tarix" kategoriyasida ko'rinardi.
    CATEGORY_CHOICES = [
        ('history', 'Mavzulashtirilgan'),
        ('certificate', 'Milliy Sertifikat'),
        ('bba', 'BBA Imtihoni'),
        ('cefr', 'CEFR'),
    ]
    QUESTION_TYPE_CHOICES = [
        ('single_choice', 'Oddiy test (bitta to\'g\'ri javob)'),
        ('image_based', 'Rasmli savol (xarita/diagramma + variantlar)'),
        ('table_based', 'Jadvalli savol (variantlar bilan)'),
        ('matching', 'Moslashtirish (I/II/III... ni a/b/c... bilan bog\'lash)'),
        ('grouped_item', 'Guruhlangan savol (umumiy A-F javob bankidan)'),
        ('open_written', 'Yozma (ochiq) savol — AI baholaydi'),
        ('gap_fill', 'Bo\'shliqni to\'ldirish (matndan aniq so\'z)'),
        ('tfng', 'TRUE / FALSE / NOT GIVEN'),
        ('writing_task', 'Writing topshirig\'i (esse/xat) — AI baholaydi'),
    ]
    # TRUE/FALSE/NOT GIVEN savolining ikki uslubi: matn faktlari uchun TRUE/FALSE, muallif
    # fikri uchun YES/NO. Uchinchi variant ("NOT GIVEN") ikkalasida ham bir xil.
    TFNG_STYLE_CHOICES = [
        ('tf', 'TRUE / FALSE / NOT GIVEN'),
        ('yn', 'YES / NO / NOT GIVEN'),
    ]
    TFNG_OPTIONS = {
        'tf': ['TRUE', 'FALSE', 'NOT GIVEN'],
        'yn': ['YES', 'NO', 'NOT GIVEN'],
    }
    IMAGE_POSITION_CHOICES = [
        ('after_body', 'Savol matnidan keyin'),
        ('before_body', 'Savol matnidan oldin'),
    ]
    # image_based/table_based render and behave exactly like single_choice (same
    # AnswerOption-based grading) — they exist as distinct choices only so admins can tag
    # a question by what it visually contains, not because grading differs.
    SINGLE_ANSWER_TYPES = ('single_choice', 'image_based', 'table_based', 'mcq')
    # O'quvchi matn yozadigan, lekin AI'siz — aniq solishtirish bilan — baholanadigan
    # turlar. Javob AttemptAnswer.text_answer'da saqlanadi.
    TEXT_INPUT_TYPES = ('gap_fill', 'tfng')
    # AI baholaydigan turlar. `writing_task` bundan tashqari premium tekshiruv talab qiladi.
    AI_GRADED_TYPES = ('open_written', 'writing_task')

    def save(self, *args, **kwargs):
        if self.question_type == 'mcq':
            self.question_type = 'single_choice'
        # Matn frontendda HTML sifatida chiqariladi — core/html_sanitize.py ga qarang.
        self.body = sanitize_rich_html(self.body)
        super().save(*args, **kwargs)

    topic = models.ForeignKey(Topic, on_delete=models.SET_NULL, null=True, blank=True, related_name='questions')
    subject = models.ForeignKey(Subject, on_delete=models.SET_NULL, null=True, blank=True, related_name='questions',
                                help_text="Savol tegishli fan. Test to'plamiga qo'shilganda avtomatik to'ldiriladi.")
    body = CKEditor5Field(
        config_name='default',
        help_text="Savol matni — qalin/kursiv, ro'yxatlar va jadvallarni CKEditor orqali "
                   "to'g'ridan-to'g'ri qo'shish mumkin (masalan 'Asr / Voqea' jadvalli savollar uchun).",
    )
    image_url = models.URLField(max_length=500, null=True, blank=True)
    image = models.ImageField(upload_to='tests/%Y/%m/', null=True, blank=True, help_text="Xarita, Venn diagramma yoki sxema rasmi.")
    image_position = models.CharField(max_length=15, choices=IMAGE_POSITION_CHOICES, default='after_body')
    audio_url = models.URLField(max_length=500, null=True, blank=True)
    difficulty = models.CharField(max_length=10, choices=DIFFICULTY_CHOICES, default='medium')
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='history')
    question_type = models.CharField(max_length=15, choices=QUESTION_TYPE_CHOICES, default='single_choice')
    points = models.PositiveIntegerField(default=1, help_text="Bu savol uchun ball og'irligi.")
    is_archived = models.BooleanField(
        # db_default: code from before this column (a rollback) can still insert questions.
        default=False, db_default=False,
        help_text="Javoblari bor savol o'chirilmaydi, arxivlanadi (o'quvchilar tarixi saqlanadi).",
    )
    # G4: content version (body/options/key). Bumped by tests_app.versioning only when the
    # content hash changes; answers keep the version they were graded against.
    # db_default: code from before versioning (a rollback) can still insert rows.
    content_version = models.PositiveIntegerField(default=1, db_default=1)
    content_hash = models.CharField(max_length=64, blank=True, default='', db_default='')
    # Ishonch: savol qayerdan olingani va kim tekshirgani. Tekshiruv faqat panel orqali
    # (QuestionReport ni hal qilish yoki qo'lda) yoziladi. db_default — eski kod qator qo'sha olsin.
    source = models.CharField(max_length=255, blank=True, default='', db_default='',
                              help_text="Manba: darslik (nashr, sahifa), rasmiy test yoki boshqa.")
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                                    blank=True, related_name='+')
    verified_at = models.DateTimeField(null=True, blank=True)
    explanation = models.TextField(
        blank=True,
        help_text="Javob izohi — foydalanuvchiga natija sahifasida ko'rsatiladi (ixtiyoriy).",
    )
    # AI yozgan izoh qoralamasi: o'quvchiga ko'rinmaydi, panelda tasdiqlangach `explanation` ga
    # o'tadi (tests_app.explanation_drafts). status: '' — yo'q, pending — tekshiruvda,
    # rejected — rad etilgan (qayta yaratilmaydi).
    explanation_draft = models.TextField(blank=True, default='', db_default='')
    explanation_draft_status = models.CharField(max_length=10, blank=True, default='', db_default='',
                                                db_index=True)
    reference_answer = models.TextField(
        blank=True,
        help_text="Ochiq savollar uchun namunaviy to'g'ri javob — Groq shu bilan solishtirib, "
                   "o'quvchining matnli javobini to'g'ri/xato deb baholaydi. Faqat shu savol "
                   "qism-savollarga (SubQuestion) bo'linmagan bo'lsa ishlatiladi.",
    )
    group = models.ForeignKey(
        'QuestionGroup', on_delete=models.CASCADE, null=True, blank=True, related_name='questions',
        help_text="Faqat 'grouped_item' turidagi savollar uchun — shu savol qaysi umumiy javob bankiga tegishli.",
    )
    correct_group_option = models.ForeignKey(
        'GroupOption', on_delete=models.SET_NULL, null=True, blank=True, related_name='+',
        help_text="Faqat 'grouped_item' turidagi savollar uchun — bankdagi to'g'ri variant.",
    )
    # --- CEFR imtihon maydonlari (boshqa toifadagi testlarda bo'sh qoladi) ---
    section = models.ForeignKey(
        'ExamSection', on_delete=models.SET_NULL, null=True, blank=True, related_name='questions',
        help_text="Savol qaysi partga (matn/audio blokiga) tegishli.",
    )
    exam_number = models.PositiveSmallIntegerField(
        null=True, blank=True,
        help_text="Imtihon varaqasidagi rasmiy raqam (1-35). Matn ichidagi {{N}} bo'shliqlari "
                   "shu raqam orqali savolga ulanadi.",
    )
    max_words = models.PositiveSmallIntegerField(
        null=True, blank=True,
        help_text="Bo'shliqqa yozish mumkin bo'lgan so'z chegarasi (masalan 'ONE WORD ONLY' — 1).",
    )
    tfng_style = models.CharField(
        max_length=2, choices=TFNG_STYLE_CHOICES, default='tf', blank=True,
        help_text="Faqat 'tfng' turi uchun — TRUE/FALSE yoki YES/NO uslubi.",
    )
    min_words = models.PositiveSmallIntegerField(
        null=True, blank=True,
        help_text="Faqat 'writing_task' uchun — talab qilinadigan eng kam so'z soni.",
    )

    @property
    def tfng_options(self):
        return self.TFNG_OPTIONS.get(self.tfng_style or 'tf', self.TFNG_OPTIONS['tf'])

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f"[{self.get_difficulty_display()}] {self.body[:50]}..."

    def clean(self):
        from django.core.exceptions import ValidationError
        # The teacher wizard builds a grouped question's QuestionGroup *after* this base
        # instance is first saved, so it sets this transient flag to defer the "grouped
        # needs a group" rule (it guarantees consistency itself). The admin's own form
        # doesn't set the flag, so admin validation stays strict.
        if getattr(self, '_skip_group_validation', False):
            return
        errors = {}
        if self.question_type == 'grouped_item' and not self.group_id:
            errors['group'] = "Guruhlangan savol uchun 'group' majburiy."
        if self.question_type != 'grouped_item' and self.group_id:
            errors['group'] = "Faqat 'grouped_item' turidagi savollarda guruh belgilanadi."
        if errors:
            raise ValidationError(errors)


class AnswerOption(models.Model):
    """A selectable answer for single_choice / image_based / table_based / matching /
    grouped_item... wait: grouped_item questions answer from GroupOption, not this model.
    Used by every OTHER type that presents lettered A/B/C/D choices."""
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='choices')
    text = models.CharField(max_length=500)
    is_correct = models.BooleanField(default=False)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f"{self.question.body[:20]} -> {self.text} ({self.is_correct})"


class MatchingPair(models.Model):
    """One row of a 'matching' question: a left-column item (I, II, III...) linked to its
    correct right-column item (a, b, c...). A row with a blank left_key is a pure distractor —
    it only appears as a selectable right-column option and never has a correct match, modeling
    exam questions where the right column has more items than the left. This single model
    drives both the visual two-column layout AND the actual per-pair grading (interactive
    drag/select-style matching, not a precomputed-combination multiple choice)."""
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='matching_pairs')
    left_key = models.CharField(
        max_length=10, blank=True,
        help_text="Chap ustun belgisi (I, II, III...). Bo'sh qoldirilsa, bu qator faqat "
                   "chalg'ituvchi (distractor) variant sifatida o'ng ustunda ko'rinadi.",
    )
    left_text = models.CharField(max_length=300, blank=True)
    right_key = models.CharField(max_length=10, help_text="O'ng ustun belgisi (a, b, c...)")
    right_text = models.CharField(max_length=500)
    order = models.IntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']
        unique_together = ('question', 'right_key')

    def __str__(self):
        return f"{self.left_key or '(distraktor)'} -> {self.right_key}) {self.right_text[:30]}"


class QuestionGroup(models.Model):
    """A shared answer bank (A, B, C...) referenced by several 'grouped_item' questions at
    once — e.g. exam items 33-35 that all pick from the same six lettered options."""
    test_set = models.ForeignKey('TestSet', on_delete=models.CASCADE, related_name='question_groups')
    instruction = models.TextField(
        help_text="Masalan: '33-35 savollarga mos javoblarni quyidagi A-F variantlaridan tanlang'",
    )
    order = models.IntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return f"{self.test_set.title} — javob banki #{self.id}"


class GroupOption(models.Model):
    group = models.ForeignKey(QuestionGroup, on_delete=models.CASCADE, related_name='options')
    label = models.CharField(max_length=5, help_text="A, B, C, D...")
    text = models.CharField(max_length=500)
    order = models.IntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']
        unique_together = ('group', 'label')

    def __str__(self):
        return f"{self.label}) {self.text[:40]}"


class SubQuestion(models.Model):
    """One lettered part (a, b...) of an 'open_written' question with multiple sub-answers,
    e.g. exam item 43: a shared context paragraph, then 'a) ... javob:' and 'b) ... javob:'.
    Optional: a plain single-part open_written question has zero SubQuestions and is graded
    directly off Question.reference_answer instead, exactly as before — this keeps every
    already-answered open question (and the real users' history on it) working unchanged."""
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='sub_questions')
    label = models.CharField(max_length=5, help_text="a, b, c...")
    text = models.TextField()
    reference_answer = models.TextField(
        help_text="Groq shu namunaviy javob bilan solishtirib, o'quvchining matnli javobini baholaydi.",
    )
    order = models.IntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']
        unique_together = ('question', 'label')

    def __str__(self):
        return f"{self.question_id} - {self.label}) {self.text[:40]}"


class TestSet(models.Model):
    subject = models.ForeignKey(Subject, on_delete=models.SET_NULL, null=True, blank=True, related_name='test_sets')
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=20, choices=Question.CATEGORY_CHOICES, default='history')
    duration_minutes = models.IntegerField(default=20)
    questions = models.ManyToManyField(Question, related_name='test_sets')
    question_order = models.JSONField(
        default=list, blank=True,
        help_text="Savollar tartibi (Question id'lari ro'yxati) — test ustaxonasidagi "
                   "drag-drop tartibi shu yerda saqlanadi. Bo'sh bo'lsa, id bo'yicha tartiblanadi.",
    )
    created_by = models.ForeignKey(
        'auth.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='test_sets',
        help_text="Testni yaratgan o'qituvchi/admin. Teacher panelda faqat o'z testlari ko'rinadi.",
    )
    is_random = models.BooleanField(default=False, help_text="One-off test generated for a single random-quiz attempt; hidden from the browsable catalog.")
    is_premium = models.BooleanField(default=True, help_text="Mock test tizimi uchun bir martalik xarid qilganlargagina ochiq. Tasodifiy test har doim bepul.")
    price = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True,
        help_text="Test narxi (so'mda). Bo'sh bo'lsa, umumiy mock test obuna rejasi narxi ishlatiladi.",
    )
    is_published = models.BooleanField(
        default=False,
        help_text="Qoralama (draft) yoki nashr etilgan. Faqat nashr etilgan testlar o'quvchilar "
                   "katalogida ko'rinadi. Tasodifiy testlar bundan mustasno.",
    )
    is_archived = models.BooleanField(
        default=False,
        help_text="Test katalogida ko'rinmaydi, lekin o'chirilmaydi — foydalanuvchilarning bu "
                   "testga oid eski urinishlari (Attempt) va ballari to'liq saqlanib qoladi.",
    )
    mock_credit_allowed = models.BooleanField(
        default=False,
        help_text="Jonli (maxsus) Respublika Mock'ga PRO MAX krediti bilan kirishga ruxsat. "
                  "Oddiy premium testlar uchun kredit doim ishlaydi.",
    )
    is_live_mock = models.BooleanField(
        default=False,
        help_text="Belgilangan vaqtda o'tkaziladigan katta jonli mock imtihon.",
    )
    scheduled_at = models.DateTimeField(
        null=True, blank=True,
        help_text="Mock imtihonning aniq boshlanish vaqti (masalan, ertaga 21:30).",
    )
    remind_users = models.ManyToManyField(
        'auth.User', blank=True, related_name='mock_reminders',
        help_text="Imtihon boshlanganda Telegram orqali eslatish so'ragan foydalanuvchilar.",
    )
    notify_all = models.BooleanField(
        default=True,
        help_text="Mock boshlanganda barcha bot foydalanuvchilariga yuborish (aks holda faqat eslatma so'raganlarga).",
    )
    notified_at = models.DateTimeField(
        null=True, blank=True,
        help_text="Jonli mock boshlanish xabari jo'natilgan vaqt (bir marta yuboriladi).",
    )
    listening_audio = models.FileField(
        upload_to='cefr/audio/%Y/%m/',
        null=True,
        blank=True,
        help_text="Butun imtihon uchun umumiy to'liq Listening audio fayli (Super admin yuklashi mumkin).",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    # G4: bumped when the question set changes or a member question gets a new version.
    content_version = models.PositiveIntegerField(default=1, db_default=1)

    def __str__(self):
        return f"{self.title} ({self.questions.count()} savol)"

    reminder_15m_sent_at = models.DateTimeField(
        null=True, blank=True,
        help_text="Jonli mock boshlanishiga 15 daqiqa qolganda eslatma jo'natilgan vaqt.",
    )
    prize_description = models.CharField(
        max_length=300, blank=True, default='',
        help_text="Respublika Mock sovrin jamg'armasi yoki sovg'alar tavsifi (masalan: '1-o'rin 500 000 so'm + Sertifikat').",
    )

    def clean(self):
        errors = {}
        if self.duration_minutes is not None and self.duration_minutes <= 0:
            errors['duration_minutes'] = "Imtihon davomiyligi 0 dan katta bo'lishi kerak."
        if self.price is not None and self.price < 0:
            errors['price'] = "Test narxi manfiy bo'lishi mumkin emas."
        if self.is_live_mock and not self.scheduled_at:
            errors['scheduled_at'] = "Jonli mock imtihon uchun boshlanish vaqti (scheduled_at) kiritilishi shart."
        if self.pk and self.is_published and self.is_live_mock and not self.questions.exists():
            errors['is_published'] = "Savollari bo'lmagan jonli mock imtihonni nashr etib bo'lmaydi."
        if errors:
            raise ValidationError(errors)

    def ordered_questions(self):
        """Questions in the teacher-defined drag-drop order (question_order), with any
        questions not yet in that list appended by id. Falls back to plain id order when
        no custom order is stored — so existing tests behave exactly as before."""
        qs = list(self.questions.all().prefetch_related('choices', 'sub_questions', 'group__options'))
        order = self.question_order or []
        if not order:
            return qs
        rank = {qid: i for i, qid in enumerate(order)}
        return sorted(qs, key=lambda q: (rank.get(q.id, len(order) + q.id)))

    @property
    def status_label(self):
        if self.is_archived:
            return "Arxivlangan"
        return "Nashr etilgan" if self.is_published else "Qoralama"

    @property
    def has_attempts(self):
        """A test with real attempts must be archived rather than hard-deleted, to keep
        students' score history intact — the teacher/admin delete flows check this."""
        return self.attempts.exists()


class Attempt(models.Model):
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='attempts')
    test = models.ForeignKey(TestSet, on_delete=models.CASCADE, null=True, blank=True, related_name='attempts')
    started_at = models.DateTimeField(auto_now_add=True, db_index=True)
    completed_at = models.DateTimeField(null=True, blank=True, db_index=True)
    score = models.FloatField(null=True, blank=True) # Percentage e.g. 85.0
    correct_answers = models.IntegerField(default=0)
    wrong_answers = models.IntegerField(default=0)
    skipped_answers = models.IntegerField(default=0)
    is_completed = models.BooleanField(default=False, db_index=True)
    # G4: TestSet.content_version when the attempt started (NULL = before versioning).
    assessment_version = models.PositiveIntegerField(null=True, blank=True)
    annotations = models.JSONField(
        default=dict, blank=True,
        help_text="O'quvchining matn ustidagi belgilari: sariq bo'yoq (highlight) va qaydlar. "
                   "Bo'lim id'si bo'yicha kalitlanadi, masalan "
                   "{'12': [{'start': 40, 'end': 58, 'color': 'yellow', 'note': ''}]}. "
                   "Faqat shu urinishga tegishli — baholashga ta'sir qilmaydi.",
    )

    tab_switches_count = models.IntegerField(default=0, help_text="Anti-cheat: brauzer oynasidan chiqishlar soni")
    is_cheating_flagged = models.BooleanField(default=False, db_index=True, help_text="Anti-cheat tomonidan chetlatilgan")
    attestation_category = models.CharField(max_length=80, blank=True, null=True, help_text="Oliy toifa, 1-toifa, 2-toifa")
    rasch_score = models.FloatField(null=True, blank=True)
    certificate_grade = models.CharField(max_length=10, blank=True, null=True)
    audio_plays = models.JSONField(
        default=dict, blank=True,
        help_text="Listening partlari necha marta eshitilgani: {'12': 2}. Klientda emas, "
                   "shu yerda sanaladi — aks holda sahifani yangilash bilan cheklovni "
                   "aylanib o'tish mumkin bo'lardi.",
    )

    # ─── Anti-Cheat maydonlari ───────────────────────────────────────────
    tab_switch_count = models.PositiveIntegerField(
        default=0,
        help_text="O'quvchi test vaqtida brauzer tabini necha marta almashtirdi.",
    )
    is_speed_flagged = models.BooleanField(
        default=False,
        help_text="Test shubhali tezlikda topshirilgan (masalan 45 savolni 3 daqiqada).",
    )

    # ─── Real BMB Stress Simulyatori (Hardcore Exam Mode) ────────────────
    is_stress_mode = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Haqiqiy BMB Stress Simulyatori rejimida topshirilgan.",
    )
    titul_answers = models.JSONField(
        default=dict,
        blank=True,
        help_text="BMB Titul varaqasida (Bubble Sheet) belgilangan javoblar: {'1': 'A', '2': 'B', ...}",
    )
    stress_stats = models.JSONField(
        default=dict,
        blank=True,
        help_text="Stress tahlili: qoralama va titul mosligi, titulga ko'chirilmaganlar soni, vaqt bosimi.",
    )

    # Javob serverga kechikib yetib kelishi mumkin (tarmoq sekin, klient soati boshqa),
    # shuning uchun vaqt tugagach ham qisqa muhlat beriladi.
    SUBMIT_GRACE_SECONDS = 15

    class Meta:
        indexes = [
            models.Index(fields=['is_completed', 'completed_at']),
            models.Index(fields=['profile', 'test', 'is_completed']),
            models.Index(fields=['test', 'is_completed']),
        ]

    def __str__(self):
        test_title = self.test.title if self.test else "Tasodifiy Test"
        return f"{self.profile.user.username} - {test_title} - {self.score or 0}%"

    @property
    def duration_minutes(self):
        return self.test.duration_minutes if self.test else 10

    @property
    def deadline(self):
        """Urinish tugaydigan aniq payt.

        Odatda bu shunchaki `started_at + test davomiyligi`. Lekin urinish jadvalga
        qo'yilgan mock'ka tegishli bo'lsa, mock'ning kirish oynasi ham chegara qo'yadi:
        oynaning oxirgi 10 daqiqasida kirgan o'quvchi 60 daqiqa emas, 10 daqiqa oladi.
        Bu chegara `classroom.MockAttempt.deadline` da hisoblanadi va shu yerda tan
        olinadi — shunda MAVJUD javob endpointlari (klassik ham, CEFR ham) hech qanday
        o'zgarishsiz mock uchun ham to'g'ri ishlaydi.
        """
        from datetime import timedelta

        mock_attempt = getattr(self, 'mock_attempt', None)
        if mock_attempt is not None:
            return mock_attempt.deadline
        return self.started_at + timedelta(minutes=self.duration_minutes)

    def seconds_left(self, now=None):
        """Urinishda qolgan vaqt. Manba — server soati: klient nima ko'rsatishidan
        qat'i nazar, imtihon shu yerda tugaydi."""
        from django.utils import timezone as _tz
        now = now or _tz.now()
        return max(0, int((self.deadline - now).total_seconds()))

    @property
    def is_time_up(self):
        """Vaqt tugadimi (kechikkan javoblar uchun qisqa muhlat bilan)."""
        from datetime import timedelta
        from django.utils import timezone as _tz
        return _tz.now() > self.deadline + timedelta(seconds=self.SUBMIT_GRACE_SECONDS)

    @property
    def time_spent_display(self):
        if not self.completed_at:
            return "Kutilmoqda"
        diff = self.completed_at - self.started_at
        minutes = int(diff.total_seconds() // 60)
        seconds = int(diff.total_seconds() % 60)
        return f"{minutes}m {seconds}s"


class AttemptAnswer(models.Model):
    attempt = models.ForeignKey(Attempt, on_delete=models.CASCADE, related_name='answers')
    # RESTRICT: a question with answers cannot be deleted on its own (it is archived
    # instead); deleting the whole attempt/test still cascades. CASCADE here used to wipe
    # students' answer history when a teacher deleted a question.
    question = models.ForeignKey(Question, on_delete=models.RESTRICT)
    # SET_NULL: editing a question's options must never delete the answers that chose
    # them; the stored is_correct keeps the grade.
    selected_choice = models.ForeignKey(AnswerOption, on_delete=models.SET_NULL, null=True, blank=True)
    # Immutable copy of the option the student chose (AnswerOption or GroupOption), taken
    # when the answer is saved and, at the latest, just before that option is edited or
    # deleted (tests_app.selection). Keeps the historical choice when the option's text,
    # correctness or position later changes or the option is removed. Never rewritten.
    selection_snapshot = models.JSONField(null=True, blank=True, editable=False)
    text_answer = models.TextField(blank=True, help_text="Bo'linmagan ochiq savol uchun o'quvchi kiritgan matnli javob.")
    open_answers = models.JSONField(
        default=dict, blank=True,
        help_text="Qism-savollarga (SubQuestion) bo'lingan ochiq savol uchun har bir band bo'yicha "
                   "javob, masalan {'a': 'Varfolomey kechasi', 'b': 'Katerina Medichi'}.",
    )
    matching_data = models.JSONField(
        default=dict, blank=True,
        help_text="Juftlashtirish savoli uchun tanlangan juftliklar, masalan {'I': 'd', 'II': 'a'}.",
    )
    grouped_option = models.ForeignKey(
        GroupOption, on_delete=models.SET_NULL, null=True, blank=True, related_name='+',
        help_text="Guruhlangan (grouped_item) savol uchun tanlangan variant.",
    )
    is_correct = models.BooleanField(default=False)
    # DTM ball bashorati (Feature 2) uchun signal: javob QACHON berilgani va unga
    # qancha vaqt ketgani. Ikkalasi ham javob saqlanganda to'ldiriladi; eski qatorlarda
    # `answered_at` bo'sh qoladi va bashorat ularni faqat to'g'ri/xato bo'yicha hisobga oladi.
    answered_at = models.DateTimeField(null=True, blank=True, db_index=True)
    time_spent_sec = models.PositiveIntegerField(null=True, blank=True)
    # G4: Question.content_version this answer was graded against (NULL = before versioning).
    question_version = models.PositiveIntegerField(null=True, blank=True)
    ai_grading_note = models.CharField(
        max_length=300, blank=True,
        help_text="Ochiq savol uchun AI bahosining qisqa izohi (nega to'g'ri/xato deb topilgani).",
    )
    open_grading = models.JSONField(
        default=dict, blank=True,
        help_text="Qism-savolli ochiq javob uchun har bir band bo'yicha AI bahosi, masalan "
                   "{'a': {'is_correct': true, 'note': '...'}, 'b': {...}}. Writing topshirig'i "
                   "uchun esa mezonlar kesimi: {'task': 4, 'coherence': 3, 'lexis': 4, "
                   "'grammar': 3, 'strengths': [...], 'improvements': [...]}.",
    )
    ai_score = models.FloatField(
        null=True, blank=True,
        help_text="Writing topshirig'i uchun AI qo'ygan umumiy ball (0-5). Tekshiruv premium "
                   "bo'lgani uchun bo'sh qolishi mumkin — o'quvchi yozgan, lekin baholatmagan.",
    )
    ai_level = models.CharField(
        max_length=5, blank=True,
        help_text="Writing javobiga qo'yilgan taxminiy CEFR darajasi (A1...C2).",
    )

    class Meta:
        unique_together = ('attempt', 'question')

    def __str__(self):
        return f"Attempt {self.attempt.id} Q:{self.question.id} -> Correct: {self.is_correct}"

    @property
    def is_skipped(self):
        qtype = self.question.question_type
        if qtype == 'open_written':
            if self.question.sub_questions.exists():
                return not any((self.open_answers or {}).values())
            return not self.text_answer.strip()
        if qtype in Question.TEXT_INPUT_TYPES or qtype == 'writing_task':
            return not self.text_answer.strip()
        if qtype == 'matching':
            return not self.matching_data
        if qtype == 'grouped_item':
            return self.grouped_option_id is None
        return self.selected_choice_id is None

    @property
    def chosen_option_text(self):
        """Text of the chosen option as the student saw it (snapshot first, live row else)."""
        snap = self.selection_snapshot or {}
        if snap.get('text') is not None:
            label = snap.get('label')
            return f"{label}) {snap['text']}" if label else snap['text']
        if self.grouped_option_id and self.grouped_option:
            return f"{self.grouped_option.label}) {self.grouped_option.text}"
        if self.selected_choice_id and self.selected_choice:
            return self.selected_choice.text
        return ''

    def grade(self):
        """Sets is_correct for every type except 'open_written' (which is graded separately,
        in a single batched Groq call across the whole attempt — see
        tests_app.services.grading). Matching questions require every non-distractor pair
        to match; there's no partial credit, consistent with how every other question type
        here counts as a single correct/wrong unit toward the attempt's score."""
        qtype = self.question.question_type
        if qtype in Question.SINGLE_ANSWER_TYPES:
            self.is_correct = bool(self.selected_choice_id and self.selected_choice.is_correct)
        elif qtype == 'matching':
            expected = {p.left_key: p.right_key for p in self.question.matching_pairs.all() if p.left_key}
            submitted = self.matching_data or {}
            self.is_correct = bool(expected) and all(submitted.get(k) == v for k, v in expected.items())
        elif qtype == 'grouped_item':
            self.is_correct = bool(self.grouped_option_id) and self.grouped_option_id == self.question.correct_group_option_id
        elif qtype in Question.TEXT_INPUT_TYPES:
            # Bo'shliq va TRUE/FALSE/NOT GIVEN — AI'siz, aniq solishtirish. Registr,
            # tinish belgisi va ortiqcha bo'sh joy hisobga olinmaydi (normalize_gap_answer).
            given = normalize_gap_answer(self.text_answer)
            accepted = {a.normalized for a in self.question.accepted_answers.all()}
            self.is_correct = bool(given) and given in accepted
        return self.is_correct


class RevisionItem(models.Model):
    """A wrong-answered question parked in the student's spaced-repetition deck (Feature 7).
    Created/updated automatically when a test finishes; removed from the active deck once the
    student re-answers it correctly (`mastered=True`). One row per (profile, question)."""

    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='revision_items')
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='revision_items')
    subject = models.ForeignKey(Subject, on_delete=models.SET_NULL, null=True, blank=True, related_name='revision_items')
    times_wrong = models.PositiveIntegerField(default=1)
    times_reviewed = models.PositiveIntegerField(default=0)
    mastered = models.BooleanField(default=False, db_index=True)
    last_reviewed_at = models.DateTimeField(null=True, blank=True)
    # Takrorlash jadvali (tests_app.revision): Leitner qutisi va keyingi takrorlash vaqti.
    # NULL — hozir takrorlanadi (eski yozuvlar ham shunday boshlanadi).
    box = models.PositiveSmallIntegerField(default=0, db_default=0)
    due_at = models.DateTimeField(null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('profile', 'question')
        ordering = ['mastered', '-times_wrong', 'updated_at']
        indexes = [models.Index(fields=['profile', 'mastered'])]

    def __str__(self):
        return f"{self.profile.user.username} — revise Q{self.question_id} (wrong x{self.times_wrong})"


class RevisionAttempt(models.Model):
    """One graded answer in the revision deck (append-only).

    RevisionItem only keeps the current Leitner box; this keeps each review so the
    Learner Twin can use it as evidence and revision schedules can be evaluated
    (7/30-day outcomes). Self-reported "master" actions are not recorded here.
    """
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='revision_attempts')
    revision_item = models.ForeignKey(RevisionItem, on_delete=models.SET_NULL, null=True, blank=True,
                                      related_name='attempts')
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='revision_attempts')
    is_correct = models.BooleanField()
    box_before = models.PositiveSmallIntegerField()
    due_at_before = models.DateTimeField(null=True, blank=True)
    answered_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        indexes = [models.Index(fields=['profile', 'answered_at'])]

    def __str__(self):
        return f"{self.profile_id} q{self.question_id} {'+' if self.is_correct else '-'}"


class AIFeedback(models.Model):
    attempt = models.OneToOneField(Attempt, on_delete=models.CASCADE, related_name='ai_feedback')
    overall_analysis = models.TextField()
    weak_topics = models.TextField(help_text="Comma-separated or JSON list of weak areas")
    strong_topics = models.TextField(help_text="Comma-separated or JSON list of strong areas")
    recommendations = models.TextField(help_text="Custom step-by-step suggestions")
    predicted_score = models.CharField(max_length=50, blank=True, help_text="Predicted National Certificate or BBA level")
    roadmap = models.JSONField(default=list, help_text="List of tasks in chronological order")
    ai_motivation = models.TextField(blank=True)
    detailed_mistakes = models.JSONField(
        default=list,
        help_text="Per-question breakdown from the AI: topic, question, student's wrong/skipped "
                   "answer, the correct answer, why it matters, and a memory aid. Empty when the "
                   "rule-based fallback (no Groq) generated this feedback instead.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"AI Feedback for Attempt {self.attempt.id}"


# ---------------------------------------------------------------------------
# CEFR imtihon bloklari (Listening / Reading / Writing)
# ---------------------------------------------------------------------------

def normalize_gap_answer(value):
    """Bo'shliqqa yozilgan javobni solishtirishga tayyorlaydi: registr, ortiqcha bo'sh
    joy, tirnoq turlari va tinish belgilari e'tiborga olinmaydi. Imtihon qog'ozida
    "Wing", "wing." va "wing" — bitta javob."""
    text = (value or '').strip().lower()
    for curly, plain in (('’', "'"), ('‘', "'"), ('“', '"'), ('”', '"')):
        text = text.replace(curly, plain)
    # Valyuta va foiz belgilari ma'noni o'zgartiradi ("$50" != "£50"); chiziqcha esa yo'q
    # ("NOT-GIVEN" == "NOT GIVEN") — audit GRADE-007. Ikkala tomon ham shu funksiyadan o'tadi.
    text = re.sub(r"[^\w\s'£$€%]", ' ', text, flags=re.UNICODE)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


class ExamSection(models.Model):
    """CEFR imtihonining bitta "Part"i: umumiy ko'rsatma, o'qish matni yoki audio (va
    xarita rasmi), hamda shu partga tegishli savollar.

    Nega alohida model: rasmiy CEFR formatida savol yakka o'zi ma'noga ega emas — 21-29
    savollar bitta matnga, 9-14 savollar bitta audioga tayanadi. Matnni har bir savolga
    nusxalash o'rniga u shu yerda bir marta turadi; frontend esa matnni chapda, savollarni
    o'ngda ko'rsatib, ikkalasini bitta ekranda ushlab turadi."""

    SKILL_CHOICES = [
        ('listening', 'Listening'),
        ('reading', 'Reading'),
        ('writing', 'Writing'),
    ]

    test_set = models.ForeignKey('TestSet', on_delete=models.CASCADE, related_name='sections')
    skill = models.CharField(max_length=10, choices=SKILL_CHOICES, default='reading')
    part_number = models.PositiveSmallIntegerField(default=1, help_text="Part 1, Part 2 ... (rasmiy raqami).")
    title = models.CharField(max_length=200, blank=True, help_text="Matn sarlavhasi, masalan 'INJURED BIRD'.")
    instruction = models.TextField(
        blank=True,
        help_text="Part ko'rsatmasi, masalan 'Read the texts. Fill in each gap with ONE word.'",
    )
    passage = CKEditor5Field(
        config_name='default', blank=True,
        help_text="O'qish matni yoki konspekt. Matn ichidagi bo'shliqlar {{9}} ko'rinishida "
                   "belgilanadi — {{...}} ichidagi raqam savolning imtihon raqami (Question.exam_number).",
    )
    audio = models.FileField(
        upload_to='cefr/audio/%Y/%m/', null=True, blank=True,
        help_text="Listening parti uchun audio fayl.",
    )
    audio_url = models.URLField(max_length=500, blank=True, help_text="Tashqi audio havolasi (fayl o'rniga).")
    audio_play_limit = models.PositiveSmallIntegerField(
        default=2,
        help_text="Audio necha marta eshittiriladi. 0 — cheksiz (mashq rejimi).",
    )
    image = models.ImageField(
        upload_to='cefr/sections/%Y/%m/', null=True, blank=True,
        help_text="Xarita/sxema rasmi — masalan Listening Part 4 (joylarni belgilash).",
    )
    duration_minutes = models.PositiveSmallIntegerField(
        null=True, blank=True,
        help_text="Shu partga ajratilgan vaqt. Bo'sh bo'lsa — testning umumiy vaqti ishlatiladi.",
    )
    order = models.IntegerField(default=0)

    class Meta:
        ordering = ['order', 'part_number', 'id']
        unique_together = ('test_set', 'skill', 'part_number')

    def __str__(self):
        return f"{self.test_set.title} — {self.get_skill_display()} Part {self.part_number}"

    @property
    def audio_src(self):
        """Audio manbai: yuklangan fayl ustunroq, bo'lmasa tashqi havola."""
        if self.audio:
            return self.audio.url
        return self.audio_url or None


class AcceptedAnswer(models.Model):
    """Bo'shliqli (gap_fill) savol uchun qabul qilinadigan javob varianti. Bir savolda bir
    nechta bo'lishi mumkin — imtihonda ko'pincha "forest" ham, "the forest" ham to'g'ri."""

    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='accepted_answers')
    text = models.CharField(max_length=200)
    order = models.IntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return f"Q{self.question_id} = {self.text}"

    @property
    def normalized(self):
        return normalize_gap_answer(self.text)


class ExamSurvey(models.Model):
    """O'quvchining imtihon tugagandan keyingi fikr-mulohazasi (qiyinligi, platforma bahosi va takliflar)."""
    DIFFICULTY_CHOICES = [
        ('easy', 'Oson'),
        ('medium', "O'rtacha"),
        ('hard', 'Qiyin'),
        ('very_hard', 'Juda murakkab'),
    ]

    attempt = models.ForeignKey(Attempt, on_delete=models.CASCADE, related_name='surveys', null=True, blank=True)
    test = models.ForeignKey(TestSet, on_delete=models.CASCADE, related_name='surveys', null=True, blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='exam_surveys', null=True, blank=True)
    author_name = models.CharField(max_length=150, blank=True, default='', help_text="Sharh muallifi ismi")
    custom_role = models.CharField(max_length=150, blank=True, default='', help_text="Masalan: 'Toshkent Davlat Yuridik Universiteti talabasi'")
    featured_badge = models.CharField(max_length=100, blank=True, default='', help_text="Masalan: 'Ona tili A+ (92 ball)'")
    is_featured = models.BooleanField(default=False, db_index=True, help_text="Landing sahifasiga chiqarilgan sharh")
    difficulty = models.CharField(max_length=20, choices=DIFFICULTY_CHOICES, default='medium')
    platform_rating = models.PositiveSmallIntegerField(default=5)  # 1-5
    comment = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        name = self.author_name or (self.user.username if self.user else "Anonim")
        return f"{name} ({self.platform_rating}★) {'[LANDING]' if self.is_featured else ''}"



class StressExamConfig(models.Model):
    """BMB Real Imtihon Zali (Stress Mode) global sozlamalari (Super Admin boshqaradi)."""
    ambient_sound_enabled = models.BooleanField(
        default=True,
        help_text="Imtihon zali foni (parta g'ichirlashi, qog'oz varaqlash, yo'tal, fon shovqini)",
    )
    ambient_volume = models.FloatField(
        default=0.6,
        help_text="Boshlang'ich audio balandligi (0.0 - 1.0)",
    )
    supervisor_voice_enabled = models.BooleanField(
        default=True,
        help_text="Nazoratchining sovuq ovozli ogohlantirishlari",
    )
    require_bubble_sheet = models.BooleanField(
        default=True,
        help_text="Faqat Titul varaqasida belgilangan javoblar rasmiy ball sifatida hisoblansin",
    )
    warning_time_minutes = models.IntegerField(
        default=10,
        help_text="Titul varaqasiga ko'chirish shoshilinch signali (daqiqa)",
    )
    bonus_xp_multiplier = models.FloatField(
        default=1.5,
        help_text="Stress rejimida topshirganlarga XP ko'paytiruvchisi (masalan 1.5x)",
    )
    supervisor_messages = models.JSONField(
        default=list,
        blank=True,
        help_text="Nazoratchi e'lonlari ro'yxati: [{'time_sec': 0, 'title': '...', 'text': '...'}]",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "BMB Stress Simulyatori Sozlamasi"

    @classmethod
    def load(cls):
        default_messages = [
            {"time_sec": -1, "title": "Imtihon boshlandi", "text": "Diqqat, barcha abituriyentlar! Imtihon boshlandi. Begona buyumlar va telefonlar qat'iyan taqiqlanadi. Javoblarni Titul varaqasiga o'z vaqtida ko'chirishni unutmang!"},
            {"time_sec": 3600, "title": "1 soat qoldi", "text": "Diqqat! Imtihon tugashiga 1 soat qoldi! Qoralamadagi javoblarni Titul varaqasiga ko'chirishni boshlang!"},
            {"time_sec": 1800, "title": "30 daqiqa qoldi", "text": "Diqqat! Imtihon tugashiga 30 daqiqa qoldi! Shoshiling, vaqt kam qolmoqda!"},
            {"time_sec": 600, "title": "Oxirgi 10 daqiqa!", "text": "Diqqat, oxirgi 10 daqiqa qoldi! Titul varaqasiga ko'chirilmagan javoblar kuyadi va baholanmaydi!"},
            {"time_sec": 300, "title": "Oxirgi 5 daqiqa!", "text": "Oxirgi 5 daqiqa! Hech kim o'rnidan turmasin, barcha e'tiborni javoblar varaqasiga qarating!"},
            {"time_sec": 0, "title": "Vaqt tugadi!", "text": "Imtihon yakunlandi! Ruchkalarni qo'ying! Titul varaqalari yig'ib olinmoqda!"},
        ]
        obj, _ = cls.objects.get_or_create(id=1, defaults={'supervisor_messages': default_messages})
        return obj



class MockRegistration(models.Model):
    """Respublika Mock imtihoniga ro'yxatdan o'tish, to'lov holati va sovrin auditi."""
    STATUS_CHOICES = [
        ('PENDING_PAYMENT', "To'lov kutilmoqda"),
        ('CONFIRMED', "Tasdiqlangan"),
        ('CANCELLED', "Bekor qilingan"),
        ('REFUNDED', "To'lov qaytarilgan"),
        ('DISQUALIFIED', "Chetlatilgan (Anti-cheat)"),
    ]
    PRIZE_STATUS_CHOICES = [
        ('NOT_ELIGIBLE', "Sovrinsiz"),
        ('PENDING_REVIEW', "Ko'rib chiqilmoqda"),
        ('APPROVED', "Sovrin tasdiqlandi"),
        ('PAID', "Topshirildi / To'landi"),
        ('DISPUTED', "Shikoyat / Bahsli"),
    ]

    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='mock_registrations')
    test = models.ForeignKey(TestSet, on_delete=models.CASCADE, related_name='mock_registrations')
    registration_id = models.CharField(max_length=24, unique=True, db_index=True)
    full_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=30)
    region = models.CharField(max_length=80, blank=True, default='')
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default='PENDING_PAYMENT', db_index=True)
    payment = models.ForeignKey(
        'premium.Payment', on_delete=models.SET_NULL, null=True, blank=True, related_name='mock_registrations'
    )
    registered_at = models.DateTimeField(auto_now_add=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    checked_in_at = models.DateTimeField(null=True, blank=True)
    prize_status = models.CharField(max_length=24, choices=PRIZE_STATUS_CHOICES, default='NOT_ELIGIBLE', db_index=True)
    prize_title = models.CharField(max_length=200, blank=True, default='')
    prize_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    admin_note = models.TextField(blank=True, default='')
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+'
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-registered_at']
        constraints = [
            models.UniqueConstraint(fields=['profile', 'test'], name='unique_profile_mock_registration'),
        ]

    @classmethod
    def generate_registration_id(cls, test_id: int) -> str:
        import secrets
        for _ in range(20):
            code = f"RM-{test_id}-{secrets.token_hex(3).upper()}"
            if not cls.objects.filter(registration_id=code).exists():
                return code
        return f"RM-{test_id}-{secrets.token_hex(5).upper()}"

    def save(self, *args, **kwargs):
        if not self.registration_id:
            self.registration_id = self.generate_registration_id(self.test_id or 0)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.registration_id} — {self.full_name} ({self.status})"


class QuestionRevision(models.Model):
    """One row per question content version (G4). Content stays inside IlmIldizi."""
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='revisions')
    version = models.PositiveIntegerField()
    content_hash = models.CharField(max_length=64)
    snapshot = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [('question', 'version')]
        ordering = ['question_id', 'version']
        verbose_name = 'Savol versiyasi'
        verbose_name_plural = 'Savol versiyalari'

    def __str__(self):
        return f"Q{self.question_id} v{self.version}"


class QuestionReport(models.Model):
    """O'quvchi savoldagi xatoni xabar qiladi; panelda ko'rib chiqiladi. Bir o'quvchi bitta savol
    uchun bir vaqtda bitta ochiq xabar qoldira oladi."""
    REASON_CHOICES = [
        ('wrong_answer', "To'g'ri javob noto'g'ri belgilangan"),
        ('no_correct', "To'g'ri variant yo'q yoki bir nechta"),
        ('typo', 'Imlo yoki matn xatosi'),
        ('off_topic', 'Mavzuga mos emas'),
        ('other', 'Boshqa'),
    ]
    STATUS_OPEN, STATUS_FIXED, STATUS_REJECTED = 'open', 'fixed', 'rejected'
    STATUS_CHOICES = [(STATUS_OPEN, 'Ochiq'), (STATUS_FIXED, 'Tuzatildi'), (STATUS_REJECTED, 'Rad etildi')]

    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='reports')
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='question_reports')
    reason = models.CharField(max_length=20, choices=REASON_CHOICES)
    message = models.CharField(max_length=500, blank=True, default='')
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=STATUS_OPEN, db_index=True)
    resolved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                                    blank=True, related_name='+')
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(fields=['profile', 'question'], condition=models.Q(status='open'),
                                    name='one_open_report_per_student_question'),
        ]
        verbose_name = 'Savol xatosi xabari'
        verbose_name_plural = 'Savol xatosi xabarlari'

    def __str__(self):
        return f'Q{self.question_id} — {self.reason} ({self.status})'
