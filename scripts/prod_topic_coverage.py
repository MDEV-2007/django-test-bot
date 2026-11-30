# Read-only: why few topics qualify for the public /mavzular pages. Aggregates only.
# Run like scripts/prod_product_metrics.py (pipe into manage.py shell -c 'import sys; exec(sys.stdin.read())').
from django.db.models import Count, Q

from learning.models import Topic
from tests_app.models import Question, TestSet
from tests_app.services.question_pool import practice_question_pool

active = Question.objects.filter(is_archived=False)
pool = practice_question_pool().filter(is_archived=False)
single = pool.filter(question_type__in=Question.SINGLE_ANSWER_TYPES)


def p(label, v):
    print(f'{label:<55} {v}')


p('Faol savollar', active.count())
p('  shundan mavzusiz (topic=NULL)', active.filter(topic__isnull=True).count())
p("Mashq havzasi (mock/premium testlarda emas)", pool.count())
p('  shundan bir javobli', single.count())
p('  shundan mavzusiz', single.filter(topic__isnull=True).count())
p('Mavzular jami', Topic.objects.count())
rows = (Topic.objects.annotate(n=Count('questions', filter=Q(questions__in=single.values('id'))),
                               total=Count('questions'))
        .order_by('-total').values_list('slug', 'total', 'n')[:25])
print('\nMavzu | jami savol | ochiq mashq savoli')
for slug, total, n in rows:
    print(f'  {slug[:50]:<50} {total:>6} {n:>6}')
print('\nTest to\'plamlari:')
p('  jami', TestSet.objects.count())
p('  e\'lon qilingan', TestSet.objects.filter(is_published=True).count())
p('  premium', TestSet.objects.filter(is_premium=True).count())
p('  jonli mock', TestSet.objects.filter(is_live_mock=True).count())
p('  savolsiz', TestSet.objects.annotate(n=Count('questions')).filter(n=0).count())
print('\nEng ko\'p savolli 10 ta e\'lon qilingan to\'plam (nom | savol):')
for title, n in (TestSet.objects.filter(is_published=True).annotate(n=Count('questions'))
                 .order_by('-n').values_list('title', 'n')[:10]):
    print(f'  {title[:60]:<60} {n:>5}')
