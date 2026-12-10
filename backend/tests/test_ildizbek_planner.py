"""Ildizbek 2.0 Phase 3: full exam plan with spaced re-practice and daily budget, plan
updates proposed (never applied) from new Twin evidence, NBA acceptance sync."""
from collections import defaultdict
from datetime import timedelta

from django.core.cache import cache
from django.utils import timezone

from intelligence import twin
from intelligence.models import LearnerSkillState, Recommendation
from tutor import plans
from tutor.context import tutor_settings
from tutor.models import LearningPlan

from .test_tutor import TutorBase, enable_twin


class ExamPlanTests(TutorBase):
    def setUp(self):
        super().setUp()
        enable_twin()
        tp = tutor_settings(self.profile)
        tp.daily_minutes = 45
        tp.save()
        self.weak_state(self.topic, p=0.3, conf=0.6)

    def test_thirty_day_plan_covers_every_day_within_budget(self):
        today = timezone.localdate()
        plan = plans.generate_plan(self.profile, 'exam', today=today, exam_date=today + timedelta(days=30),
                                   use_ai=False)
        by_day = defaultdict(list)
        for t in plan.tasks.all():
            by_day[t.scheduled_date].append(t)
        self.assertEqual(plan.period_end, today + timedelta(days=30))
        self.assertEqual(len(by_day), 30)  # every day except the exam day itself
        for day, tasks in by_day.items():
            if len(tasks) > 1:
                self.assertLessEqual(sum(t.duration_minutes for t in tasks), 45, day)
        self.assertTrue(any(t.source == 'spaced' for t in plan.tasks.all()))
        self.assertGreaterEqual(plan.tasks.filter(task_type='checkpoint').count(), 4)
        weak_sessions = plan.tasks.filter(topic=self.topic).exclude(source='spaced').count()
        self.assertGreaterEqual(weak_sessions, 2)
        self.assertIn('mezoni', plan.objective)
        self.assertEqual(plan.status, 'proposed')  # never active without the student


class PlanUpdateTests(TutorBase):
    def setUp(self):
        super().setUp()
        enable_twin()
        self.state = self.weak_state(self.topic, p=0.3, conf=0.6)
        today = timezone.localdate()
        self.plan = plans.generate_plan(self.profile, 'weekly', today=today, use_ai=False)
        plans.accept_plan(self.profile, self.plan.id)
        cache.clear()

    def test_mastered_topic_proposes_update_with_diff(self):
        self.assertIsNone(self.client.get('/api/tutor/plans/today/').json()['plan_update'])
        cache.clear()
        LearnerSkillState.objects.filter(pk=self.state.pk).update(p_mastery=0.97, confidence=0.9,
                                                                  last_practiced_at=timezone.now())
        update = self.client.get('/api/tutor/plans/today/').json()['plan_update']
        self.assertIsNotNone(update)
        self.assertIn('Amir Temur', update['removed'])
        self.plan.refresh_from_db()
        self.assertEqual(self.plan.status, 'active')  # nothing applied automatically
        # Same proposal is returned again, not regenerated.
        self.assertEqual(self.client.get('/api/tutor/plans/today/').json()['plan_update']['plan_id'],
                         update['plan_id'])
        r = self.client.post(f"/api/tutor/plans/{update['plan_id']}/accept/", {'replace': True}, format='json')
        self.assertEqual(r.status_code, 200)
        self.plan.refresh_from_db()
        self.assertEqual(self.plan.status, 'archived')
        self.assertEqual(LearningPlan.objects.get(pk=update['plan_id']).replaces_id, self.plan.id)

    def test_completed_task_accepts_matching_recommendation(self):
        task = self.plan.tasks.filter(topic=self.topic).first()
        rec = Recommendation.objects.create(profile=self.profile, action_type='practice', target_topic=self.topic,
                                            reason='r', expected_duration_s=300, model_version='nba-rules-1.0.0')
        self.client.patch(f'/api/tutor/tasks/{task.id}/', {'status': 'completed'}, format='json')
        rec.refresh_from_db()
        self.assertIsNotNone(rec.accepted_at)
        self.assertEqual(twin.TWIN_VERSION, self.state.model_version)
