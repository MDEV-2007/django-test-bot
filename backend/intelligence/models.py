"""Learner Digital Twin storage (docs/intelligence/MODEL_INTEGRATION_MAP.md §1.3).

Values from different model versions are never mixed: every row carries model_version
and lookups always filter by it. History is append-only so state can be replayed.
"""
from django.db import models


class ModelParameterSet(models.Model):
    """Versioned parameters for one math model (B §7). No row -> code defaults are used."""
    name = models.CharField(max_length=40)
    version = models.CharField(max_length=40)
    params = models.JSONField(default=dict)
    dataset_version = models.CharField(max_length=80, blank=True, default='')
    trained_at = models.DateTimeField(null=True, blank=True)
    metrics = models.JSONField(default=dict, blank=True)
    code_version = models.CharField(max_length=40, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['name', 'version'], name='intel_param_name_version')]

    def __str__(self):
        return f'{self.name} {self.version}'


class LearnerSkillState(models.Model):
    """Current BKT state of one learner on one skill (v1 skill = learning.Topic)."""
    profile = models.ForeignKey('accounts.Profile', on_delete=models.CASCADE, related_name='skill_states')
    topic = models.ForeignKey('learning.Topic', on_delete=models.CASCADE, related_name='learner_states')
    model_version = models.CharField(max_length=40)
    p_mastery = models.FloatField()
    evidence_alpha = models.FloatField(default=1.0)
    evidence_beta = models.FloatField(default=1.0)
    confidence = models.FloatField()
    attempts = models.PositiveIntegerField(default=0)
    correct = models.PositiveIntegerField(default=0)
    last_practiced_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(
            fields=['profile', 'topic', 'model_version'], name='intel_state_profile_topic_version')]

    def __str__(self):
        return f'{self.profile_id}/{self.topic_id} {self.p_mastery:.2f}'


class LearnerSkillEvent(models.Model):
    """One applied observation: what the state was before and after (append-only)."""
    SOURCE_CHOICES = [
        ('test', 'Test (AttemptAnswer)'),
        ('sprint', 'Sprint / Blitz / Loop Sprint (QuizSessionAnswer)'),
        ('revision', 'Revision review (RevisionAttempt)'),
    ]

    profile = models.ForeignKey('accounts.Profile', on_delete=models.CASCADE, related_name='skill_events')
    topic = models.ForeignKey('learning.Topic', on_delete=models.CASCADE, related_name='+')
    model_version = models.CharField(max_length=40)
    source = models.CharField(max_length=16, choices=SOURCE_CHOICES)
    # Id in the source table (see SOURCE_CHOICES); no FK so history survives
    # content clean-up and one column serves every future source.
    source_id = models.PositiveBigIntegerField()
    question_id = models.PositiveBigIntegerField()
    is_correct = models.BooleanField()
    weight = models.FloatField(default=1.0)
    p_before = models.FloatField()
    p_after = models.FloatField()
    observed_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(
            fields=['model_version', 'source', 'source_id'], name='intel_event_once_per_source')]
        indexes = [models.Index(fields=['profile', 'topic', 'model_version'])]


class Recommendation(models.Model):
    """One Next Best Action shown to a learner, with why, and what they did with it."""
    ACTION_CHOICES = [
        ('revision', 'Takrorlash vaqti kelgan xatolar'),
        ('diagnostic', "Ma'lumot kam: qisqa diagnostik sprint"),
        ('practice', 'Zaif mavzu: maqsadli sprint'),
        ('new_topic', 'Yangi mavzu'),
        ('mixed', 'Aralash mashq'),
    ]
    profile = models.ForeignKey('accounts.Profile', on_delete=models.CASCADE, related_name='recommendations')
    action_type = models.CharField(max_length=16, choices=ACTION_CHOICES)
    target_topic = models.ForeignKey('learning.Topic', on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name='+')
    subject_id_snapshot = models.PositiveBigIntegerField(null=True, blank=True)
    reason = models.CharField(max_length=255)
    expected_duration_s = models.PositiveIntegerField()
    difficulty = models.CharField(max_length=10, blank=True, default='')
    confidence = models.FloatField(null=True, blank=True)
    # Rule inputs at decision time (mastery, confidence, due count...) for diagnostics.
    context = models.JSONField(default=dict, blank=True)
    # Structured explanation (Phase 3): {reason_key, variables, candidates}
    explanation = models.JSONField(default=dict, blank=True)
    model_version = models.CharField(max_length=40)
    shown_at = models.DateTimeField(auto_now_add=True, db_index=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    skipped_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=['profile', 'shown_at'])]

    def __str__(self):
        return f'{self.profile_id} {self.action_type} {self.target_topic_id}'


class TopicSuggestion(models.Model):
    """AI-proposed topic for an untagged question. Nothing changes until an admin accepts:
    accepting sets Question.topic, rejecting keeps the row so the question is not re-asked."""
    PENDING, ACCEPTED, REJECTED = 'pending', 'accepted', 'rejected'
    STATUS_CHOICES = [(PENDING, 'Tekshiruvda'), (ACCEPTED, 'Tasdiqlangan'), (REJECTED, 'Rad etilgan')]

    question = models.OneToOneField('tests_app.Question', on_delete=models.CASCADE, related_name='topic_suggestion')
    suggested_topic = models.ForeignKey('learning.Topic', on_delete=models.CASCADE, related_name='+')
    final_topic = models.ForeignKey('learning.Topic', on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='+')
    # Topic the question had before an accept/auto-tag (an old umbrella topic), for revert.
    previous_topic = models.ForeignKey('learning.Topic', on_delete=models.SET_NULL, null=True, blank=True,
                                       related_name='+')
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=PENDING, db_index=True)
    model_name = models.CharField(max_length=80, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')

    def __str__(self):
        return f'q{self.question_id} -> {self.suggested_topic_id} ({self.status})'


class Experiment(models.Model):
    """A/B study (spec A §14). Created as draft; assignment only happens while running.
    Starting one needs the owner's consent/data decision (minors) — see IMPLEMENTATION_STATUS."""
    DRAFT, RUNNING, STOPPED = 'draft', 'running', 'stopped'
    key = models.SlugField(max_length=60, unique=True)
    hypothesis = models.TextField()
    arms = models.JSONField(default=list, help_text="Arm names; first one is the control")
    status = models.CharField(max_length=10, default=DRAFT,
                              choices=[(DRAFT, 'Draft'), (RUNNING, 'Running'), (STOPPED, 'Stopped')])
    started_at = models.DateTimeField(null=True, blank=True)
    stopped_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.key} ({self.status})'


class ExperimentAssignment(models.Model):
    experiment = models.ForeignKey(Experiment, on_delete=models.CASCADE, related_name='assignments')
    profile = models.ForeignKey('accounts.Profile', on_delete=models.CASCADE, related_name='experiment_assignments')
    arm = models.CharField(max_length=40)
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['experiment', 'profile'], name='intel_one_arm_per_learner')]


class ItemExposure(models.Model):
    """Per-item exposure counter per time window (Phase 2: prevent overexposure)."""
    question = models.ForeignKey('tests_app.Question', on_delete=models.CASCADE, related_name='exposures')
    window_start = models.DateField()
    count = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['question', 'window_start'], name='intel_exposure_per_window')]
        indexes = [models.Index(fields=['question', 'window_start'])]

    def __str__(self):
        return f'q{self.question_id} {self.window_start} x{self.count}'


class SubjectReviewer(models.Model):
    """A subject expert allowed to review AI topic suggestions and explanation drafts of one
    subject (no other admin rights)."""
    user = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='review_subjects')
    subject = models.ForeignKey('tests_app.Subject', on_delete=models.CASCADE, related_name='reviewers')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'subject'], name='intel_reviewer_once')]

    def __str__(self):
        return f'{self.user_id} -> {self.subject_id}'
