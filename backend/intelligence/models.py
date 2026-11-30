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
