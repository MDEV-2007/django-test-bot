"""Experiment assignment: deterministic, sticky, only while an experiment is running."""
import hashlib

from django.utils import timezone

from .models import Experiment, ExperimentAssignment


def arm_for(profile, key):
    """The learner's arm in a running experiment, else None (callers keep default behaviour)."""
    experiment = Experiment.objects.filter(key=key, status=Experiment.RUNNING).first()
    if experiment is None or not experiment.arms:
        return None
    digest = hashlib.sha256(f'{key}:{profile.pk}'.encode()).hexdigest()
    arm = experiment.arms[int(digest[:8], 16) % len(experiment.arms)]
    assignment, _ = ExperimentAssignment.objects.get_or_create(
        experiment=experiment, profile=profile, defaults={'arm': arm})
    return assignment.arm


def start(experiment):
    experiment.status, experiment.started_at = Experiment.RUNNING, timezone.now()
    experiment.save(update_fields=['status', 'started_at'])
