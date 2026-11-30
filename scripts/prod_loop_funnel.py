# Read-only learning-loop funnel (aggregates only, writes nothing).
# Run: Get-Content -Raw scripts\prod_loop_funnel.py | ssh root@<host> "cd /opt/ilmildizi && docker compose exec -T web python manage.py shell -c 'import sys; exec(sys.stdin.read())'"
#
# A loop row is created by GET /api/v1/loop/current/ (dashboard card mount), so "created" is not "started".
# Stage reach comes from current_stage (monotonic within a row) + server-checked answers in QuizSessionAnswer.
# Not recorded anywhere: opening the loop modal / seeing the cheat sheet, flashcard flips in the cleanup stage.
from datetime import timedelta
from statistics import median

from django.db.models import Count, Max, Min
from django.utils import timezone

from learning_loop.models import DailyLearningLoop as L
from sprint.models import QuizSessionAnswer

ORDER = [L.STAGE_1_WARMUP, L.STAGE_2_SPRINT, L.STAGE_3_CLEANUP, L.STAGE_4_ARENA, L.STAGE_5_COMPLETED]
NO_DATA = "MA'LUMOT YO'Q"


def run(label, since):
    qs = L.objects.filter(user__profile__role='student')
    if since:
        qs = qs.filter(created_at__gte=since)
    rows = list(qs.values('id', 'user_id', 'cycle_number', 'current_stage', 'session_mistakes_ids',
                          'is_chest_claimed', 'arena_won', 'sprint_session_id', 'arena_session_id',
                          'sprint_session__question_ids', 'arena_session__question_ids', 'created_at'))
    sess_ids = {r['sprint_session_id'] for r in rows} | {r['arena_session_id'] for r in rows}
    sess_ids.discard(None)
    agg = {a['session_id']: a for a in QuizSessionAnswer.objects.filter(session_id__in=sess_ids)
           .values('session_id').annotate(n=Count('question', distinct=True), first=Min('answered_at'),
                                          last=Max('answered_at'))}

    for r in rows:
        r['i'] = ORDER.index(r['current_stage'])
        s, a = agg.get(r['sprint_session_id']), agg.get(r['arena_session_id'])
        r['sprint_n'] = s['n'] if s else 0
        r['arena_n'] = a['n'] if a else 0
        r['sprint_q'] = len(set(r['sprint_session__question_ids'] or []))
        r['arena_q'] = len(set(r['arena_session__question_ids'] or []))
        r['mistakes'] = bool(r['session_mistakes_ids'])
        r['sprint_secs'] = (s['last'] - s['first']).total_seconds() if s else None
        r['start_delay'] = (s['first'] - r['created_at']).total_seconds() if s else None

    steps = [
        ('1. Loop yaratilgan (dashboard avtomatik)', lambda r: True),
        ('2. Shpargalka ko\'rilgan', None),
        ('3. Shpargalkadan sprintga o\'tilgan', lambda r: r['i'] >= 1),
        ('4. Sprint boshlangan (>=1 javob)', lambda r: r['sprint_n'] >= 1),
        ('5. Sprint tugatilgan (bosqich o\'tdi)', lambda r: r['i'] >= 2),
        ('6. Xatolar bosqichiga kirgan', lambda r: r['i'] >= 2 and r['mistakes']),
        ('   Xatolar: kartochka bilan ishlash boshlangan', None),
        ('7. Xatolar bosqichi tugatilgan', lambda r: r['i'] >= 3 and r['mistakes']),
        ('8. Arenaga kirgan', lambda r: r['i'] >= 3),
        ('9. Arena boshlangan (>=1 javob)', lambda r: r['arena_n'] >= 1),
        ('10. Arena tugatilgan = loop yakunlangan', lambda r: r['i'] >= 4),
        ('11. Mukofot (sandiq) berilgan', lambda r: r['is_chest_claimed']),
    ]

    users = {r['user_id'] for r in rows}
    print(f'\n######## {label}: {len(rows)} sikl, {len(users)} o\'quvchi ########')
    print(f'{"Bosqich":<48}{"sikl":>7}{"% oldingi":>11}{"o\'quvchi":>10}{"% oldingi":>11}{"% jami":>9}')
    prev_l = prev_u = None
    for name, fn in steps:
        if fn is None:
            print(f'{name:<48}{NO_DATA:>48}')
            continue
        hit = [r for r in rows if fn(r)]
        nl, nu = len(hit), len({r['user_id'] for r in hit})
        pl = f'{100 * nl / prev_l:.1f}%' if prev_l else '-'
        pu = f'{100 * nu / prev_u:.1f}%' if prev_u else '-'
        tot = f'{100 * nu / len(users):.1f}%' if users else '-'
        print(f'{name:<48}{nl:>7}{pl:>11}{nu:>10}{pu:>11}{tot:>9}')
        prev_l, prev_u = nl, nu

    # Faqat birinchi sikl (restart siklari "qaytgan" o'quvchilarni ko'paytirib yubormasin).
    first = [r for r in rows if r['cycle_number'] == 1]
    print(f'\nFaqat 1-sikllar ({len(first)} ta), qayerda to\'xtagan (hozirgi bosqich):')
    for i, st in enumerate(ORDER):
        print(f'  {st:<34}{sum(1 for r in first if r["i"] == i):>6}')

    print('\nTo\'xtab qolganlar tafsiloti (barcha sikllar):')
    st2 = [r for r in rows if r['i'] == 1]
    buckets = [(0, 0), (1, 3), (4, 6), (7, 11), (12, 99)]
    print(f'  Sprintda qolgan: {len(st2)} sikl; javoblar soni bo\'yicha:')
    for lo, hi in buckets:
        print(f'    {lo}-{hi if hi < 99 else "+"} javob: {sum(1 for r in st2 if lo <= r["sprint_n"] <= hi)}')
    print(f'  Sprintdagi BARCHA savolga javob bergan, lekin bosqich o\'tmagan: '
          f'{sum(1 for r in st2 if r["sprint_q"] and r["sprint_n"] >= min(r["sprint_q"], 12))}')
    st3 = [r for r in rows if r['i'] == 2]
    print(f'  Xatolar bosqichida qolgan: {len(st3)}')
    st4 = [r for r in rows if r['i'] == 3]
    print(f'  Arenada qolgan: {len(st4)}; 0 javob: {sum(1 for r in st4 if r["arena_n"] == 0)}; '
          f'barcha savolga javob berib o\'tmagan: {sum(1 for r in st4 if r["arena_q"] and r["arena_n"] >= r["arena_q"])}')
    st5 = [r for r in rows if r['i'] == 4]
    print(f'  Yakunlangan, lekin mukofotsiz: {sum(1 for r in st5 if not r["is_chest_claimed"])} / {len(st5)}')
    print(f'  Restart qilingan sikllar (cycle>1): {sum(1 for r in rows if r["cycle_number"] > 1)}')

    secs = [r['sprint_secs'] for r in rows if r['sprint_secs'] is not None and r['i'] >= 2]
    if secs:
        print(f'  Tugatilgan sprint davomiyligi, median: {median(secs) / 60:.1f} daqiqa')
    delays = [r['start_delay'] for r in rows if r['start_delay'] is not None]
    if delays:
        print(f'  Loop yaratilgandan 1-sprint javobigacha, median: {median(delays) / 60:.1f} daqiqa')
    sq = [r['sprint_q'] for r in rows if r['sprint_q']]
    if sq:
        print(f'  Sprint savollari (median / min): {median(sq)} / {min(sq)}; arena savollari median: '
              f'{median([r["arena_q"] for r in rows if r["arena_q"]] or [0])}')


run('OXIRGI 30 KUN', timezone.now() - timedelta(days=30))
run('BUTUN DAVR', None)


def arena_diagnostics():
    """Arenada to'xtaganlar: raqibga yutqazganmi? Mukofotsiz yakunlar: qaysi shart bajarilmagan?"""
    from learning_loop.views import _ghost_moves
    qs = L.objects.filter(user__profile__role='student').exclude(arena_session=None)
    print('\n######## ARENA VA MUKOFOT DIAGNOSTIKASI ########')
    groups = {'arenada qolgan, hamma savolga javob bergan': [], 'arena tugatilgan': []}
    for loop in qs.filter(current_stage__in=[L.STAGE_4_ARENA, L.STAGE_5_COMPLETED]).select_related('arena_session', 'sprint_session'):
        ids = list(loop.arena_session.question_ids or [])
        res = dict(loop.arena_session.answers.values_list('question_id', 'is_correct'))
        if loop.current_stage == L.STAGE_4_ARENA:
            if not ids or len(res) < len(set(ids)):
                continue
            key = 'arenada qolgan, hamma savolga javob bergan'
        else:
            key = 'arena tugatilgan'
        player = sum(1 for q in ids if res.get(q) is True)
        ghost = sum(_ghost_moves(loop, len(ids)))
        groups[key].append(player >= ghost)
        if loop.current_stage == L.STAGE_5_COMPLETED and not loop.is_chest_claimed:
            s_n = loop.sprint_session.answers.values('question').distinct().count() if loop.sprint_session_id else 0
            s_q = len(set(loop.sprint_session.question_ids or [])) if loop.sprint_session_id else 0
            print(f'  mukofotsiz: sprint javob {s_n}/{s_q} (kerak >= {max(1, min(s_q, 6))}), '
                  f'arena javob {len(res)}/{len(set(ids))} (kerak >= {max(1, min(len(set(ids)), 2))})')
    for k, v in groups.items():
        print(f'  {k}: {len(v)} ta, shundan raqibni yutgan/durang {sum(v)}, yutqazgan {len(v) - sum(v)}')


arena_diagnostics()
