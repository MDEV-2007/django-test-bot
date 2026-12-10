from django.db import models
from accounts.models import Profile

class Topic(models.Model):
    # `tests_app.Question.CATEGORY_CHOICES` bilan bir xil ro'yxat (ikkalasi ham imtihon
    # turini bildiradi). Bittasiga qo'shsangiz — ikkinchisiga ham qo'shing.
    CATEGORY_CHOICES = [
        ('history', 'Mavzulashtirilgan'),
        ('certificate', 'Milliy Sertifikat'),
        ('bba', 'BBA Imtihoni'),
        ('cefr', 'CEFR'),
    ]
    title = models.CharField(max_length=200)
    slug = models.SlugField(unique=True)
    description = models.TextField(blank=True)
    # String FK ('app.Model') avoids a circular import: tests_app.models already imports
    # learning.Topic, so importing tests_app.Subject here directly would cycle.
    subject = models.ForeignKey('tests_app.Subject', on_delete=models.SET_NULL, null=True, blank=True, related_name='topics')
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='history')
    order = models.IntegerField(default=0)
    icon_name = models.CharField(max_length=50, default='book')

    class Meta:
        ordering = ['order']

    def __str__(self):
        return f"[{self.get_category_display()}] {self.title}"

class Lesson(models.Model):
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, related_name='lessons')
    title = models.CharField(max_length=200)
    content = models.TextField(help_text="Lesson reading notes and material in HTML or Markdown")
    video_url = models.URLField(max_length=500, blank=True, help_text="YouTube video havolasi (ixtiyoriy).")
    created_by = models.ForeignKey(
        'auth.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='lessons',
        help_text="Darsni yaratgan o'qituvchi/admin. Teacher panelda faqat o'z darslari ko'rinadi.",
    )
    is_published = models.BooleanField(
        default=False,
        help_text="Faqat nashr etilgan darslar o'quvchilarga ko'rinadi.",
    )
    order = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['order']

    def __str__(self):
        return f"{self.topic.title} - {self.title}"

    @property
    def status_label(self):
        return "Nashr etilgan" if self.is_published else "Qoralama"

class VideoLesson(models.Model):
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name='videos')
    title = models.CharField(max_length=200)
    video_url = models.URLField(max_length=500)
    duration_seconds = models.IntegerField(default=0)
    order = models.IntegerField(default=0)
    is_premium = models.BooleanField(default=True, help_text="Faqat premium (oylik obuna) foydalanuvchilarga ochiq")

    class Meta:
        ordering = ['order']

    def __str__(self):
        return f"Video: {self.title}"

    @property
    def duration_display(self):
        minutes = self.duration_seconds // 60
        seconds = self.duration_seconds % 60
        return f"{minutes:02d}:{seconds:02d}"

class AudioLesson(models.Model):
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name='audios')
    title = models.CharField(max_length=200)
    audio_url = models.URLField(max_length=500)
    duration_seconds = models.IntegerField(default=0)
    order = models.IntegerField(default=0)
    is_premium = models.BooleanField(default=True, help_text="Faqat premium (oylik obuna) foydalanuvchilarga ochiq")

    class Meta:
        ordering = ['order']

    def __str__(self):
        return f"Audio: {self.title}"

    @property
    def duration_display(self):
        minutes = self.duration_seconds // 60
        seconds = self.duration_seconds % 60
        return f"{minutes:02d}:{seconds:02d}"


class FlashcardDeck(models.Model):
    subject = models.ForeignKey('tests_app.Subject', on_delete=models.CASCADE, related_name='flashcard_decks')
    title = models.CharField(max_length=200, help_text="Masalan: Family & Society, Asosiy Sanalar...")
    icon = models.CharField(max_length=50, default='zap', help_text="Lucide ikonka")
    level = models.CharField(max_length=50, default="Boshlang'ich")
    cards_count = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f"{self.subject.name} - {self.title}"

class Flashcard(models.Model):
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, null=True, blank=True, related_name='flashcards')
    deck = models.ForeignKey('FlashcardDeck', on_delete=models.CASCADE, null=True, blank=True, related_name='cards')
    front = models.TextField()
    back = models.TextField()
    example_or_context = models.TextField(blank=True, default='')
    mnemonic_tip = models.CharField(max_length=255, blank=True, default='')

    @property
    def front_text(self):
        return self.front

    @property
    def back_text(self):
        return self.back

    def __str__(self):
        title = self.lesson.title if self.lesson else (self.deck.title if self.deck else (self.front[:30] if self.front else str(self.id)))
        return f"Flashcard for {title}"

class Bookmark(models.Model):
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='bookmarks')
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name='bookmarked_by')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('profile', 'lesson')

    def __str__(self):
        return f"{self.profile.user.username} bookmarked {self.lesson.title}"


class Reel(models.Model):
    """TikTok / Instagram Reels formatidagi vertikal mini-dars va savollar modeli."""
    GRADIENT_CHOICES = [
        ('rose', 'Qizil Otash (Rose/Pink)'),
        ('sky', 'Moviy Osmon (Sky/Cyan)'),
        ('emerald', 'Yashil Zumrad (Emerald/Teal)'),
        ('purple', 'Binafsharang Neon (Purple/Indigo)'),
        ('amber', 'Oltin Quyosh (Amber/Orange)'),
    ]

    subject_name = models.CharField(max_length=100, help_text="Masalan: Tarix, Ona tili, Biologiya")
    subject_slug = models.CharField(max_length=100, db_index=True, help_text="Masalan: tarix, ona-tili, biologiya")
    category_badge = models.CharField(max_length=150, help_text="Masalan: Amir Temur & Anqara jangi (1402)")
    tagline = models.CharField(max_length=100, default="Bilasizmi?", help_text="Masalan: Bilasizmi?, Eng ko'p xato qilingan!, Oltin Qoida")
    hook = models.CharField(max_length=300, help_text="Diqqatni tortuvchi savol yoki fakt sarlavhasi")
    fact = models.TextField(help_text="2-3 ta qisqa va qiziqarli tushuntirish jumlasi")
    takeaway = models.CharField(max_length=300, help_text="Oltin xulosa / imtihon qoidasi")

    # Interaktiv mikrokvest
    quiz_question = models.TextField(help_text="Variantli savol matni")
    quiz_options = models.JSONField(default=list, help_text="4 ta variantlar ro'yxati")
    quiz_correct_index = models.IntegerField(default=0, help_text="To'g'ri variant indeksi (0, 1, 2 yoki 3)")
    quiz_explanation = models.TextField(blank=True, help_text="Javob berilgach ko'rsatiladigan qisqa tushuntirish")

    source_question = models.ForeignKey(
        'tests_app.Question', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='derived_reels', help_text="Platformadagi qiyin test savoli bilan bog'lanish"
    )

    gradient_theme = models.CharField(max_length=30, choices=GRADIENT_CHOICES, default='purple')
    media_type = models.CharField(
        max_length=20,
        default='text',
        choices=[('text', 'Interaktiv Matn & Savol'), ('video', 'Video Reel')],
        help_text="Reel formati: matnli interaktiv kvest yoki to'liq vertikal video"
    )
    video_url = models.URLField(max_length=500, blank=True, default='', help_text="MP4 video yoki streaming havolasi")
    video_file = models.FileField(upload_to='reels_videos/', blank=True, null=True, help_text="Yuklangan video fayli")

    is_published = models.BooleanField(default=True, db_index=True, help_text="O'quvchilar lentasiga chiqarish")
    order = models.IntegerField(default=0)

    likes_count = models.IntegerField(default=0)
    shares_count = models.IntegerField(default=0)
    views_count = models.IntegerField(default=0)

    # Mini-savolga berilgan javoblar hisobi — "o'quvchilarning N% i xato qilgan" ko'rsatkichi
    # shu ikki sondan hisoblanadi (ilgari klientda reel id'sidan to'qib chiqarilardi).
    answers_count = models.PositiveIntegerField(default=0)
    wrong_answers_count = models.PositiveIntegerField(default=0)

    created_by = models.ForeignKey(
        'auth.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='created_reels'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-order', '-id']
        verbose_name = "Bilim Reel"
        verbose_name_plural = "Bilim Reels"

    def __str__(self):
        status = "🟢 Nashr" if self.is_published else "🟡 Qoralama"
        media_icon = "🎬" if self.media_type == 'video' else "📝"
        return f"{status} {media_icon} [{self.subject_name}] {self.hook[:50]}"

    def get_gradient_css(self):
        gradients = {
            'rose': 'linear-gradient(145deg, #881337 0%, #4c0519 50%, #0f172a 100%)',
            'sky': 'linear-gradient(145deg, #0c4a6e 0%, #082f49 50%, #030712 100%)',
            'emerald': 'linear-gradient(145deg, #064e3b 0%, #022c22 50%, #020617 100%)',
            'purple': 'linear-gradient(145deg, #581c87 0%, #3b0764 50%, #030712 100%)',
            'amber': 'linear-gradient(145deg, #1e1b4b 0%, #311042 50%, #0f172a 100%)',
        }
        return gradients.get(self.gradient_theme, gradients['purple'])

    def to_dict(self, include_answer=True):
        """`include_answer=False` — o'quvchi lentasi uchun: to'g'ri variant va izoh faqat
        javob yuborilgandan keyin (/reels/answer/) qaytadi (javob +XP beradi)."""
        # Ro'yxatda `comments_total` annotatsiyasi bo'lsa — qo'shimcha so'rovsiz (N+1 yo'q).
        c_count = getattr(self, 'comments_total', None)
        if c_count is None:
            try:
                c_count = self.comments.count()
            except Exception:
                c_count = 0

        v_url = ''
        if self.video_file:
            try:
                v_url = self.video_file.url
            except Exception:
                v_url = ''
        if not v_url:
            v_url = self.video_url

        return {
            'id': self.id,
            'subject_name': self.subject_name,
            'subject_slug': self.subject_slug,
            'category_badge': self.category_badge,
            'tagline': self.tagline,
            'hook': self.hook,
            'fact': self.fact,
            'takeaway': self.takeaway,
            'gradient': self.get_gradient_css(),
            'media_type': self.media_type,
            'video_url': v_url,
            'quiz': {
                'question': self.quiz_question,
                'options': self.quiz_options,
                **({'correct_index': self.quiz_correct_index, 'explanation': self.quiz_explanation}
                   if include_answer else {}),
            },
            'likes': self.likes_count,
            'shares': self.shares_count,
            'views': self.views_count,
            'comments_count': c_count,
            'is_published': self.is_published,
            'author': {
                'id': self.created_by.id,
                'name': self.created_by.get_full_name() or self.created_by.username,
                'username': self.created_by.username,
            } if self.created_by else None,
        }


class ReelComment(models.Model):
    """Reels videosi/savoliga qoldirilgan izohlar va javoblar."""
    reel = models.ForeignKey(Reel, on_delete=models.CASCADE, related_name='comments')
    user = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='reel_comments')
    parent = models.ForeignKey('self', on_delete=models.CASCADE, null=True, blank=True, related_name='replies')
    text = models.TextField(max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']
        verbose_name = "Reel Izohi"
        verbose_name_plural = "Reel Izohlari"

    def __str__(self):
        return f"{self.user.username}: {self.text[:30]}"

    def to_dict(self):
        full_name = self.user.get_full_name() or self.user.first_name or self.user.username
        avatar = ""
        role = 'student'
        is_superadmin = False
        is_teacher = False
        try:
            profile = getattr(self.user, 'profile', None)
            if profile and getattr(profile, 'avatar_url', None):
                avatar = profile.avatar_url
            if profile:
                role = getattr(profile, 'role', 'student')
                is_superadmin = getattr(profile, 'is_superadmin', False)
                is_teacher = getattr(profile, 'is_teacher', False)
            elif self.user.is_superuser:
                role = 'superadmin'
                is_superadmin = True
        except Exception:
            avatar = ""
        return {
            'id': self.id,
            'user_id': self.user_id,
            'user_name': full_name,
            'username': self.user.username,
            'user_avatar': avatar,
            'role': role,
            'is_superadmin': is_superadmin,
            'is_teacher': is_teacher,
            'text': self.text,
            'parent_id': self.parent_id,
            'replies_count': self.replies.count(),
            'created_at': self.created_at.strftime('%d.%m.%Y, %H:%M'),
        }


class ReelReaction(models.Model):
    """O'quvchining reelga bosgan "yoqdi" yoki xatcho'pi. Ikkalasi ham mustaqil:
    bitta reel uchun har bir turdan ko'pi bilan bitta yozuv bo'ladi."""
    LIKE = 'like'
    SAVE = 'save'
    KIND_CHOICES = [(LIKE, 'Yoqdi'), (SAVE, "Xatcho'p")]

    reel = models.ForeignKey(Reel, on_delete=models.CASCADE, related_name='reactions')
    user = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='reel_reactions')
    kind = models.CharField(max_length=10, choices=KIND_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['reel', 'user', 'kind'], name='uniq_reel_reaction'),
        ]
        indexes = [models.Index(fields=['user', 'kind'])]
        verbose_name = "Reel reaksiyasi"
        verbose_name_plural = "Reel reaksiyalari"

    def __str__(self):
        return f"{self.user.username} {self.kind} reel#{self.reel_id}"


# ============================================================
# COMMUNITY FEED (HAMJAMIYAT LENTASI)
# ============================================================

class CommunityPost(models.Model):
    """O'quvchilar tomonidan platformada ulashilgan test natijalari, sertifikatlar va postlar."""
    POST_TYPES = (
        ('test_result', 'Test Natijasi'),
        ('certificate', 'Milliy Sertifikat'),
        ('achievement', 'Yutuq'),
        ('sos_question', 'SOS Savol'),
        ('edu_clip', 'Bilim Klipi'),
    )

    author = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='community_posts')
    attempt = models.ForeignKey('tests_app.Attempt', on_delete=models.SET_NULL, null=True, blank=True, related_name='community_posts')
    test = models.ForeignKey('tests_app.TestSet', on_delete=models.SET_NULL, null=True, blank=True, related_name='community_posts')

    post_type = models.CharField(max_length=20, choices=POST_TYPES, default='test_result')
    title = models.CharField(max_length=255)
    subject_name = models.CharField(max_length=100, default='Asosiy')
    subject_slug = models.CharField(max_length=50, default='tarix')

    score = models.FloatField(null=True, blank=True)
    grade = models.CharField(max_length=30, blank=True)
    correct_count = models.IntegerField(default=0)
    total_questions = models.IntegerField(default=0)

    caption = models.TextField(blank=True, max_length=1000)
    image_url = models.CharField(max_length=500, blank=True)
    custom_image = models.ImageField(upload_to='community_posts/', blank=True, null=True)

    exam_track = models.CharField(max_length=40, default='DTM_SERTIFIKAT', db_index=True)
    poll_data = models.JSONField(default=dict, blank=True, help_text="SOS savol so'rovnoma ma'lumotlari")
    video_url = models.URLField(max_length=500, blank=True, default='')
    video_duration = models.IntegerField(default=30)
    linked_quiz_question_ids = models.JSONField(default=list, blank=True)

    likes_count = models.PositiveIntegerField(default=0)
    comments_count = models.PositiveIntegerField(default=0)
    is_pinned = models.BooleanField(default=False)
    # Moderatsiya: yetarli shikoyatdan keyin avtomatik yashiriladi; admin qaytara oladi.
    is_hidden = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-is_pinned', '-created_at']
        verbose_name = "Hamjamiyat Posti"
        verbose_name_plural = "Hamjamiyat Postlari"

    def __str__(self):
        return f"{self.author.username} - {self.title} ({self.score}%)"

    def sos_answer_revealed_to_author(self):
        """Test yechish paytida chiqarilgan SOS (`author_reveal_at`) — muallif rasmiy javobni
        shu vaqtgacha ko'rmaydi, aks holda SOS testning javob kalitiga aylanadi."""
        from django.utils.dateparse import parse_datetime
        from django.utils import timezone

        reveal_at = parse_datetime(str((self.poll_data or {}).get('author_reveal_at') or ''))
        return reveal_at is None or timezone.now() >= reveal_at

    def public_poll_data(self, current_user=None):
        """So'rovnoma lentada: to'g'ri javob va izoh faqat ovoz bergan (yoki muallif)
        foydalanuvchiga; kim nimaga ovoz bergani (`voted_users`) hech kimga chiqmaydi."""
        poll = dict(getattr(self, 'poll_data', None) or {})
        if not poll:
            return poll
        poll.pop('ai_explanation', None)
        if self.post_type == 'sos_question':
            from tutor.sos import public_view
            shown = public_view(self, current_user)
            if shown is not None:
                poll['ai_explanation'] = shown
        voted = poll.pop('voted_users', {}) or {}
        uid = str(getattr(current_user, 'id', '') or '')
        user_choice = voted.get(uid) if uid else None
        is_author = bool(uid) and uid == str(self.author_id)
        if is_author and not self.sos_answer_revealed_to_author():
            is_author = False
        if not (user_choice or is_author):
            poll.pop('correct_option', None)
            poll.pop('explanation', None)
        poll['user_choice'] = user_choice
        return poll

    def to_dict(self, current_user=None):
        profile = getattr(self.author, 'profile', None)
        author_name = self.author.get_full_name() or self.author.first_name or self.author.username
        author_avatar = getattr(profile, 'avatar_url', '') if profile else ''
        author_level = getattr(profile, 'level', 1) if profile else 1
        author_role = getattr(profile, 'role', 'student') if profile else ('superadmin' if self.author.is_superuser else 'student')
        author_is_superadmin = getattr(profile, 'is_superadmin', self.author.is_superuser) if profile else self.author.is_superuser
        author_is_teacher = getattr(profile, 'is_teacher', False) if profile else False

        # `.all()` — lenta `prefetch_related('reactions')` qiladi, shuning uchun bu yerda
        # qo'shimcha so'rov yo'q. Ilgari `.filter(...)` prefetch'ni chetlab o'tib, har post
        # uchun 5 ta so'rov yuborardi (50 post = 250+ so'rov).
        reactions = list(self.reactions.all())
        user_reaction = None
        if current_user and current_user.is_authenticated:
            user_reaction = next((r.reaction_type for r in reactions if r.user_id == current_user.id), None)

        # Reaksiyalar hisobi turlari bo'yicha
        reaction_counts = {kind: 0 for kind in ('fire', 'clap', 'trophy', 'heart')}
        for r in reactions:
            if r.reaction_type in reaction_counts:
                reaction_counts[r.reaction_type] += 1

        img = self.image_url
        custom_img = getattr(self, 'custom_image', None)
        if not img and custom_img:
            try:
                img = custom_img.url
            except Exception:
                img = ''

        can_delete = False
        if current_user and current_user.is_authenticated:
            can_delete = (current_user.id == self.author_id)

        is_pinned = getattr(self, 'is_pinned', False)

        # Sertifikat kartasi natija sahifasidagi bilan bir xil raqamlarni ko'rsatishi uchun
        # urinishning Rasch natijasi (feed `select_related('attempt')` qiladi — qo'shimcha so'rov yo'q).
        rasch = None
        if self.attempt_id:
            annotations = getattr(self.attempt, 'annotations', None)
            raw_rasch = annotations.get('rasch') if isinstance(annotations, dict) else None
            if isinstance(raw_rasch, dict):
                rasch = {
                    'scaled_score': raw_rasch.get('scaled_score'),
                    'percentage': raw_rasch.get('percentage'),
                    'grade': raw_rasch.get('grade'),
                }

        return {
            'id': self.id,
            'attempt_id': self.attempt_id,
            'rasch': rasch,
            'completed_at': self.attempt.completed_at.isoformat() if self.attempt_id and getattr(self.attempt, 'completed_at', None) else None,
            'author': {
                'id': self.author_id,
                'name': author_name,
                'username': self.author.username,
                'avatar': author_avatar,
                'level': author_level,
                'role': author_role,
                'is_superadmin': author_is_superadmin,
                'is_teacher': author_is_teacher,
            },
            'post_type': self.post_type,
            'title': self.title,
            'subject_name': self.subject_name,
            'subject_slug': self.subject_slug,
            'score': self.score,
            'grade': self.grade,
            'correct_count': self.correct_count,
            'total_questions': self.total_questions,
            'caption': self.caption,
            'image_url': img,
            'test_id': self.test_id,
            'attempt_id': self.attempt_id,
            'likes_count': self.likes_count,
            'comments_count': self.comments_count,
            'is_pinned': is_pinned,
            'can_delete': can_delete,
            'reaction_counts': reaction_counts,
            'user_reaction': user_reaction,
            'exam_track': getattr(self, 'exam_track', 'DTM_SERTIFIKAT'),
            'poll_data': self.public_poll_data(current_user),
            'video_url': getattr(self, 'video_url', ''),
            'video_duration': getattr(self, 'video_duration', 30),
            'linked_quiz_question_ids': getattr(self, 'linked_quiz_question_ids', []),
            'created_at': self.created_at.strftime('%d.%m.%Y %H:%M') if self.created_at else '',
        }


class CommunityPostReport(models.Model):
    """Postga shikoyat. Bitta foydalanuvchi bitta postga bir marta."""
    REASONS = (
        ('spam', 'Spam / reklama'),
        ('abuse', "Haqorat / so'kinish"),
        ('harassment', "Ta'qib / bezorilik"),
        ('hate', 'Nafrat / kamsitish'),
        ('violence', "Zo'ravonlik / tahdid"),
        ('adult', '18+ kontent'),
        ('child_safety', 'Bolalar xavfsizligi (pedofiliya)'),
        ('self_harm', "O'z-o'ziga zarar / suitsid"),
        ('privacy', "Shaxsiy ma'lumotlar oshkor"),
        ('misinformation', "Yolg'on ma'lumot"),
        ('cheating', "Javob tarqatish / ko'chirish"),
        ('other', 'Boshqa'),
    )
    # Darhol yashiriladigan (moderator ko'rib chiqquncha) og'ir sabablar
    SEVERE_REASONS = ('child_safety',)
    post = models.ForeignKey('CommunityPost', on_delete=models.CASCADE, related_name='reports')
    reporter = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='post_reports')
    reason = models.CharField(max_length=20, choices=REASONS, default='other')
    details = models.TextField(blank=True, default='', max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('post', 'reporter')
        verbose_name = "Post shikoyati"
        verbose_name_plural = "Post shikoyatlari"


class CommunityPostReaction(models.Model):
    """Postga bildirilgan emodzi reaksiyalar: fire, clap, trophy, heart"""
    REACTION_TYPES = (
        ('fire', 'Olov'),
        ('clap', 'Qarsak'),
        ('trophy', 'Kubok'),
        ('heart', 'Yurak'),
    )
    post = models.ForeignKey(CommunityPost, on_delete=models.CASCADE, related_name='reactions')
    user = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='post_reactions')
    reaction_type = models.CharField(max_length=15, choices=REACTION_TYPES, default='fire')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('post', 'user')
        verbose_name = "Post Reaksiyasi"
        verbose_name_plural = "Post Reaksiyalari"


class CommunityPostComment(models.Model):
    """Post ostidagi tabrik va izohlar hamda javoblar."""
    post = models.ForeignKey(CommunityPost, on_delete=models.CASCADE, related_name='comments')
    user = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='community_comments')
    parent = models.ForeignKey('self', on_delete=models.CASCADE, null=True, blank=True, related_name='replies')
    text = models.TextField(max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']
        verbose_name = "Post Izohi"
        verbose_name_plural = "Post Izohlari"

    def to_dict(self):
        profile = getattr(self.user, 'profile', None)
        role = getattr(profile, 'role', 'student') if profile else ('superadmin' if self.user.is_superuser else 'student')
        is_superadmin = getattr(profile, 'is_superadmin', self.user.is_superuser) if profile else self.user.is_superuser
        is_teacher = getattr(profile, 'is_teacher', False) if profile else False
        return {
            'id': self.id,
            'user_id': self.user_id,
            'user_name': self.user.get_full_name() or self.user.first_name or self.user.username,
            'username': self.user.username,
            'user_avatar': getattr(profile, 'avatar_url', '') if profile else '',
            'role': role,
            'is_superadmin': is_superadmin,
            'is_teacher': is_teacher,
            'text': self.text,
            'parent_id': self.parent_id,
            'replies_count': self.replies.count(),
            'created_at': self.created_at.strftime('%d.%m.%Y %H:%M'),
        }


# ============================================================
# KUTUBXONA (LIBRARY: DARSLIKLAR VA QO'LLANMALAR)
# ============================================================

class Book(models.Model):
    """Platformadagi maktab darsliklari, qo'llanmalar, jadvallar va manbalar."""
    CATEGORY_CHOICES = (
        ('textbook', 'Maktab darsligi'),
        ('manual', "Qo'llanma & Spravochnik"),
        ('collection', "Testlar to'plami"),
        ('tables', "Xronologiya & Jadvallar"),
    )

    GRADE_CHOICES = (
        ('all', 'Barcha uchun'),
        ('5', '5-sinf'),
        ('6', '6-sinf'),
        ('7', '7-sinf'),
        ('8', '8-sinf'),
        ('9', '9-sinf'),
        ('10', '10-sinf'),
        ('11', '11-sinf'),
        ('abiturient', 'Abituriyent'),
    )

    title = models.CharField(max_length=255, verbose_name="Kitob nomi")
    description = models.TextField(blank=True, verbose_name="Tavsif")
    author = models.CharField(max_length=200, blank=True, verbose_name="Muallif(lar)")
    subject = models.ForeignKey(
        'tests_app.Subject', on_delete=models.SET_NULL, null=True, blank=True, related_name='library_books',
        verbose_name="Fan"
    )
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, default='textbook', verbose_name="Turi")
    grade = models.CharField(max_length=20, choices=GRADE_CHOICES, default='all', verbose_name="Sinf / Bosqich")

    file = models.FileField(upload_to='library/books/', blank=True, null=True, verbose_name="PDF fayli")
    file_url = models.URLField(max_length=500, blank=True, verbose_name="Tashqi PDF havolasi")
    file_size = models.CharField(max_length=50, blank=True, default='15 MB', verbose_name="Fayl hajmi")
    page_count = models.IntegerField(default=0, verbose_name="Sahifalar soni")
    year = models.IntegerField(null=True, blank=True, verbose_name="Nashr yili")

    cover_image = models.ImageField(upload_to='library/covers/', blank=True, null=True, verbose_name="Muqova rasmi")
    cover_color = models.CharField(
        max_length=100, default='from-blue-600 to-indigo-800',
        help_text="CSS gradient sinflari yoki Hex rang (masalan: from-amber-600 to-orange-800)"
    )

    is_premium = models.BooleanField(default=False, verbose_name="Faqat Premium")
    coin_price = models.IntegerField(default=0, verbose_name="Tanga narxi (0 = bepul)")
    is_published = models.BooleanField(default=True, verbose_name="Nashr qilingan")

    views_count = models.PositiveIntegerField(default=0, verbose_name="Ko'rishlar soni")
    downloads_count = models.PositiveIntegerField(default=0, verbose_name="Yuklab olishlar soni")

    created_by = models.ForeignKey(
        'auth.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='created_books',
        verbose_name="Yuklagan foydalanuvchi"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['grade', 'title']
        verbose_name = "Kitob / Qo'llanma"
        verbose_name_plural = "Kutubxona kitoblari"

    def __str__(self):
        return f"{self.title} ({self.get_grade_display()})"

    def to_dict(self, current_user=None):
        cover_url = ''
        if self.cover_image:
            try:
                cover_url = self.cover_image.url
            except Exception:
                cover_url = ''

        pdf_url = ''
        if self.file:
            try:
                pdf_url = self.file.url
            except Exception:
                pdf_url = ''
        if not pdf_url:
            pdf_url = self.file_url

        is_bookmarked = False
        if current_user and current_user.is_authenticated:
            is_bookmarked = self.bookmarks.filter(user=current_user).exists()

        subj_name = self.subject.name if self.subject else 'Umumiy'
        subj_slug = self.subject.slug if self.subject else 'general'
        subj_color = getattr(self.subject, 'color', '#3b82f6')

        return {
            'id': self.id,
            'title': self.title,
            'description': self.description,
            'author': self.author,
            'subject_name': subj_name,
            'subject_slug': subj_slug,
            'subject_color': subj_color,
            'category': self.category,
            'category_display': self.get_category_display(),
            'grade': self.grade,
            'grade_display': self.get_grade_display(),
            'file_url': pdf_url,
            'file_size': self.file_size or '15 MB',
            'page_count': self.page_count,
            'year': self.year,
            'cover_image': cover_url,
            'cover_color': self.cover_color,
            'is_premium': self.is_premium,
            'coin_price': self.coin_price,
            'views_count': self.views_count,
            'downloads_count': self.downloads_count,
            'is_bookmarked': is_bookmarked,
            'created_at': self.created_at.strftime('%d.%m.%Y') if self.created_at else '',
        }


class BookBookmark(models.Model):
    user = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='book_bookmarks')
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name='bookmarks')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'book')
        ordering = ['-created_at']
        verbose_name = "Saqlangan kitob"
        verbose_name_plural = "Saqlangan kitoblar"




class CommunityStory(models.Model):
    """Do'stlarning kunlik Streak-Story'lari va O'quv markazlarining Promo-Story'lari."""
    STORY_TYPES = (
        ('streak', 'Kunlik Streak Story'),
        ('certificate', 'Sertifikat Story'),
        ('promo', "O'quv Markaz Promo Story"),
    )
    author = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='community_stories', null=True, blank=True)
    center = models.ForeignKey('core.EducationCenter', on_delete=models.CASCADE, null=True, blank=True, related_name='promo_stories')
    story_type = models.CharField(max_length=20, choices=STORY_TYPES, default='streak')
    exam_track = models.CharField(max_length=40, default='DTM_SERTIFIKAT', db_index=True)
    title = models.CharField(max_length=255)
    caption = models.TextField(blank=True)
    media_url = models.CharField(max_length=500, blank=True)
    badge = models.CharField(max_length=50, blank=True, default='')
    cta_text = models.CharField(max_length=100, blank=True, default='')
    cta_link = models.CharField(max_length=300, blank=True, default='')
    views_count = models.PositiveIntegerField(default=0)
    expires_at = models.DateTimeField(db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Hamjamiyat Story"
        verbose_name_plural = "Hamjamiyat Story'lari"

    def __str__(self):
        return f"{self.title} ({self.story_type})"
