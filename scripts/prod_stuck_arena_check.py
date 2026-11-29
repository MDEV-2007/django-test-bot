# Read-only: loops left in STAGE_4_ARENA although every arena question was answered.
# Prints loop ids, dates and counts only (no names). Changes nothing.
# Run like scripts/prod_product_metrics.py (pipe into manage.py shell -c 'import sys; exec(sys.stdin.read())').
from django.utils import timezone

from learning_loop.models import DailyLearningLoop as L
from sprint.models import QuizSessionAnswer

today = timezone.localdate()
rows = []
# values(): faqat eski ustunlar — skript yangi migratsiyadan oldin ham ishlaydi.
for r in (L.objects.filter(current_stage=L.STAGE_4_ARENA, user__profile__role='student')
          .exclude(arena_session=None)
          .values('id', 'date', 'cycle_number', 'arena_session_id', 'arena_session__question_ids',
                  'sprint_session_id')):
    ids = set(r['arena_session__question_ids'] or [])
    answered = set(QuizSessionAnswer.objects.filter(session_id=r['arena_session_id'])
                   .values_list('question_id', flat=True))
    if ids and ids <= answered:
        sprint_n = (QuizSessionAnswer.objects.filter(session_id=r['sprint_session_id'])
                    .values('question').distinct().count() if r['sprint_session_id'] else 0)
        rows.append((r['id'], r['date'], r['cycle_number'], len(ids), sprint_n))

print(f'STAGE_4 da qolgan, arena to\'liq javoblangan sikllar: {len(rows)}')
print(f'{"loop_id":>8} {"sana":>11} {"sikl":>5} {"arena":>6} {"sprint javob":>13} {"bugunmi":>8}')
for pk, date, cycle, n, sprint_n in sorted(rows, key=lambda r: r[1]):
    print(f'{pk:>8} {date.isoformat():>11} {cycle:>5} {n:>6} {sprint_n:>13} {"ha" if date == today else "yo`q":>8}')
print("Bu sikllar avtomatik o'zgartirilmaydi: server faqat bugungi siklni yopadi "
      "(GET/answer/advance faqat bugungi sana bo'yicha ishlaydi).")
