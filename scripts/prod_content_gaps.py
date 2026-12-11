# Read-only content worklist (audit CO-01): per subject, active questions without a topic or
# an explanation, AI draft status, and the most-missed questions that still lack an
# explanation (ids only — what an expert should write first). Writes nothing.
# Run like scripts/prod_product_metrics.py (pipe into manage.py shell -c 'import sys; exec(sys.stdin.read())').
from django.db.models import Count, Q

from tests_app.models import AttemptAnswer, Question

active = Question.objects.filter(is_archived=False)
print(f"{'Fan':<14}{'jami':>7}{'mavzusiz':>10}{'izohsiz':>9}{'AI qoralama kutmoqda':>22}")
for r in (active.values('subject__name')
          .annotate(n=Count('id'), no_topic=Count('id', filter=Q(topic__isnull=True)),
                    no_expl=Count('id', filter=Q(explanation='')),
                    drafts=Count('id', filter=Q(explanation='', explanation_draft_status='pending')))
          .order_by('-n')):
    print(f"{str(r['subject__name']):<14}{r['n']:>7}{r['no_topic']:>10}{r['no_expl']:>9}{r['drafts']:>22}")

print('\nEng ko\'p xato qilingan, izohsiz savollar (birinchi yoziladiganlar):')
missed = (AttemptAnswer.objects.filter(is_correct=False, question__is_archived=False, question__explanation='')
          .values('question_id', 'question__subject__name').annotate(wrong=Count('id')).order_by('-wrong')[:40])
for r in missed:
    print(f"  #{r['question_id']:<7} {str(r['question__subject__name']):<12} xato javoblar: {r['wrong']}")
