"""Ildiz AI — Personal AI Tutor storage.

Only what no other app already holds: the learner's own tutor settings, a small explicit
memory, the bounded chat history, and learning plans. Mastery, assessment results and
recommendations stay in their own apps (intelligence, tests_app) and are read, never copied.
"""
from django.db import models
from django.db.models import Q


class TutorProfile(models.Model):
    """Student-provided learning settings. Never inferred by the model."""
    STYLE_CHOICES = [('', 'Aniqlanmagan'), ('simple', 'Sodda'), ('detailed', 'Batafsil'),
                     ('examples', 'Misollar bilan')]
    profile = models.OneToOneField('accounts.Profile', on_delete=models.CASCADE, related_name='tutor_profile')
    goal = models.CharField(max_length=200, blank=True)
    daily_minutes = models.PositiveSmallIntegerField(default=30)
    exam_target = models.CharField(max_length=60, blank=True)
    exam_date = models.DateField(null=True, blank=True)
    explanation_style = models.CharField(max_length=12, choices=STYLE_CHOICES, blank=True)
    # Reminders are opt-in (consent); default off.
    reminders_enabled = models.BooleanField(default=False)
    last_reminder_date = models.DateField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)


class TutorMemory(models.Model):
    """Small explicit notes the tutor may reuse. Raw answers are never stored here."""
    KIND_CHOICES = [('note', "O'quvchi eslatmasi"), ('difficulty', 'Qiyinchilik'),
                    ('milestone', 'Yutuq'), ('strategy', 'Ish bergan usul')]
    SOURCE_CHOICES = [('student', "O'quvchi"), ('system', 'Tizim')]
    profile = models.ForeignKey('accounts.Profile', on_delete=models.CASCADE, related_name='tutor_memories')
    kind = models.CharField(max_length=12, choices=KIND_CHOICES, default='note')
    source = models.CharField(max_length=8, choices=SOURCE_CHOICES, default='student')
    text = models.CharField(max_length=300)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['profile', '-created_at'])]


class TutorConversation(models.Model):
    """One chat thread. Title is the first user message, trimmed; the student can delete a thread."""
    profile = models.ForeignKey('accounts.Profile', on_delete=models.CASCADE, related_name='tutor_conversations')
    title = models.CharField(max_length=80)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)

    class Meta:
        ordering = ['-updated_at', '-id']
        indexes = [models.Index(fields=['profile', '-updated_at'])]


class TutorMessage(models.Model):
    """Bounded chat history (retention: tutor.chat.HISTORY_RETENTION_DAYS)."""
    ROLE_CHOICES = [('user', 'user'), ('assistant', 'assistant')]
    profile = models.ForeignKey('accounts.Profile', on_delete=models.CASCADE, related_name='tutor_messages')
    # Null only for rows written before threads existed (0002 moves them into one thread).
    conversation = models.ForeignKey(TutorConversation, on_delete=models.CASCADE, null=True, blank=True,
                                     related_name='messages')
    role = models.CharField(max_length=10, choices=ROLE_CHOICES)
    text = models.TextField(max_length=6000)
    plan = models.ForeignKey('LearningPlan', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['created_at', 'id']
        indexes = [models.Index(fields=['profile', 'created_at'])]


class LearningPlan(models.Model):
    TYPE_CHOICES = [('daily', 'Kunlik'), ('weekly', 'Haftalik'), ('exam', 'Imtihonga tayyorgarlik')]
    STATUS_CHOICES = [('proposed', 'Taklif'), ('active', 'Faol'), ('archived', 'Arxiv'),
                      ('cancelled', 'Bekor qilingan')]
    profile = models.ForeignKey('accounts.Profile', on_delete=models.CASCADE, related_name='learning_plans')
    plan_type = models.CharField(max_length=8, choices=TYPE_CHOICES)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='proposed', db_index=True)
    title = models.CharField(max_length=120)
    objective = models.CharField(max_length=300, blank=True)
    exam_target = models.CharField(max_length=60, blank=True)
    period_start = models.DateField()
    period_end = models.DateField()
    # 'ai' when the LLM ordered/phrased a validated candidate set, 'rules' for the fallback.
    generated_by = models.CharField(max_length=8, default='rules')
    model_version = models.CharField(max_length=40, blank=True)
    replaces = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    archived_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['profile', 'status', 'period_start'])]
        constraints = [
            models.UniqueConstraint(fields=['profile', 'plan_type', 'period_start'],
                                    condition=Q(status='active'), name='tutor_one_active_plan_per_period'),
        ]


class LearningPlanTask(models.Model):
    """One planned activity. Task status is what the student did with the plan; learning
    evidence comes only from the Twin (see tutor.plans.task_evidence) — never from here."""
    TYPE_CHOICES = [('revision', 'Takrorlash'), ('diagnostic', 'Diagnostika'), ('practice', 'Mashq'),
                    ('new_topic', 'Yangi mavzu'), ('mixed', 'Aralash mashq'), ('checkpoint', 'Nazorat testi')]
    PRIORITY_CHOICES = [('high', 'Yuqori'), ('medium', "O'rta"), ('low', 'Past')]
    STATUS_CHOICES = [('pending', 'Kutilmoqda'), ('started', 'Boshlangan'), ('completed', 'Bajarildi'),
                      ('skipped', "O'tkazib yuborildi")]
    plan = models.ForeignKey(LearningPlan, on_delete=models.CASCADE, related_name='tasks')
    order = models.PositiveSmallIntegerField(default=0)
    scheduled_date = models.DateField()
    subject = models.ForeignKey('tests_app.Subject', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    topic = models.ForeignKey('learning.Topic', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    task_type = models.CharField(max_length=12, choices=TYPE_CHOICES)
    title = models.CharField(max_length=160)
    duration_minutes = models.PositiveSmallIntegerField()
    difficulty = models.CharField(max_length=8, blank=True)
    priority = models.CharField(max_length=6, choices=PRIORITY_CHOICES, default='medium')
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending')
    reason = models.CharField(max_length=200, blank=True)
    source = models.CharField(max_length=12, default='nba')
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['scheduled_date', 'order', 'id']
        indexes = [models.Index(fields=['plan', 'scheduled_date'])]


class TutorLesson(models.Model):
    """One interactive lesson on a topic. Progress lives here so a reload resumes it;
    learning evidence does not: check answers go through the Sprint pipeline
    (QuizSession mode tutor_check) into the Learner Twin."""
    STATE_CHOICES = [('not_started', 'Boshlanmagan'), ('in_progress', 'Davom etmoqda'),
                     ('awaiting_answer', 'Javob kutilmoqda'), ('feedback', 'Fikr-mulohaza'),
                     ('completed', 'Yakunlandi'), ('needs_revision', 'Takrorlash kerak')]
    ACTIVE_STATES = ('not_started', 'in_progress', 'awaiting_answer', 'feedback')
    profile = models.ForeignKey('accounts.Profile', on_delete=models.CASCADE, related_name='tutor_lessons')
    subject = models.ForeignKey('tests_app.Subject', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    topic = models.ForeignKey('learning.Topic', on_delete=models.CASCADE, related_name='+')
    state = models.CharField(max_length=16, choices=STATE_CHOICES, default='not_started')
    strategy = models.CharField(max_length=16)
    strategy_reason = models.CharField(max_length=200, blank=True)
    failed_strategies = models.JSONField(default=list, blank=True)
    step = models.PositiveSmallIntegerField(default=1)
    total_steps = models.PositiveSmallIntegerField(default=3)
    attempts_on_step = models.PositiveSmallIntegerField(default=0)
    explanation = models.TextField(blank=True)
    explanation_by = models.CharField(max_length=8, default='rules')
    feedback = models.TextField(blank=True)
    quiz_session = models.ForeignKey('sprint.QuizSession', on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name='+')
    current_question = models.ForeignKey('tests_app.Question', on_delete=models.SET_NULL, null=True, blank=True,
                                         related_name='+')
    checks_total = models.PositiveSmallIntegerField(default=0)
    checks_correct = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-updated_at', '-id']
        indexes = [models.Index(fields=['profile', 'state', '-updated_at'])]
