import re
import time
from django.utils import timezone
from django.core.cache import cache
from django.db.models import Q
from core.ai_client import ask_groq
from .models import Topic, Lesson, VideoLesson, AudioLesson, Flashcard

# Daily per-user cap on AI-backed mentor answers, to bound Groq API cost. Beyond this the
# mentor still replies, but from the rule-based fallback instead of calling the LLM.
#
# Ilgari bu bitta raqam (30) edi — bepul va PRO uchun bir xil. Ya'ni AI Mentor obunaning
# qiymati emas, hammaga bir xil bepul xizmat edi: xarajat obunachi bo'lmaganlarga ham
# ketardi, PRO esa buning uchun hech nima bermasdi. Endi limit tarif farqi:
# obuna bo'lmagan o'quvchi kuniga 5 ta AI javob oladi, PRO — 50 ta.
# Single source: premium.entitlements.AI_LIMITS.
from premium.entitlements import AI_LIMITS  # noqa: E402

MENTOR_AI_DAILY_LIMIT_FREE = AI_LIMITS['free']['chat_per_day']
MENTOR_AI_DAILY_LIMIT_PRO = AI_LIMITS['pro']['chat_per_day']


def mentor_daily_limit(is_pro):
    return MENTOR_AI_DAILY_LIMIT_PRO if is_pro else MENTOR_AI_DAILY_LIMIT_FREE


def _mentor_ai_allowed(user_id, is_pro=False, limit=None):
    """Increments today's mentor-AI counter for a user and returns whether they are
    still under the daily limit. Uses the cache (resets naturally at end of day).
    PRO users get a higher limit (mentor_daily_limit), not an unlimited one — every
    answer is a paid Groq call."""
    key = f"mentor_ai:{user_id}:{timezone.localdate().isoformat()}"
    try:
        count = cache.get_or_set(key, 0, 60 * 60 * 26)
        cache.incr(key)
    except ValueError:
        cache.set(key, 1, 60 * 60 * 26)
        count = 0
    return count < (limit if limit is not None else mentor_daily_limit(is_pro))


# Separate from the daily cost cap above: bounds how many mentor requests one user can fire
# per minute, so a single user (or a script) can't hold many concurrent Groq streaming
# connections open at once and starve the worker pool for everyone else under real traffic.
MENTOR_RATE_LIMIT_PER_MIN = 8


def _mentor_rate_limited(user_id):
    key = f"mentor_rate:{user_id}:{int(time.time() // 60)}"
    try:
        count = cache.incr(key)
    except ValueError:
        cache.set(key, 1, 65)
        count = 1
    return count > MENTOR_RATE_LIMIT_PER_MIN

STOPWORDS = {
    'va', 'bu', 'bir', 'uchun', 'haqida', 'nima', 'qanday', 'kim', 'qachon',
    'the', 'is', 'a', 'an', 'of', 'in', 'on', 'about', 'what', 'who', 'when',
    'menga', 'mening', 'sizga', 'iltimos', 'ayting', 'gapiring', 'tushuntiring',
}

def _mentor_system_prompt(subject_name):
    return (
        f"Sen IlmIldizi ta'lim ilovasidagi AI Mentorsan. Foydalanuvchi hozir '{subject_name}' "
        f"fanini o'rganyapti — asosan shu fan bo'yicha, Milliy sertifikat va imtihonlarga "
        f"tayyorgarlik yuzasidan yordam berasan. Faqat o'zbek tilida, aniq va qisqa (3-6 gap) "
        f"javob ber. Agar foydalanuvchi xabarida 'Kontekst:' bilan boshlangan qism berilgan "
        f"bo'lsa, javobingizni shu kontekstga tayangan holda tuz, lekin uni so'zma-so'z takrorlama. "
        f"Sana, ism va raqamlarni faqat aniq bilsang yoz; ishonching komil bo'lmasa, taxminiy "
        f"raqam o'ylab topma — o'rniga 'aniq sanani darslikdan tekshiring' deb ayt. Noto'g'ri "
        f"fakt imtihonga tayyorlanayotgan o'quvchi uchun javob bermaslikdan ko'ra yomonroq. "
        + _subject_instructions(subject_name)
    )


def _subject_instructions(subject_name):
    from intelligence.adapters import adapter_for
    return adapter_for(subject_name)['ai_instructions']


def _strip_html(text):
    return re.sub('<[^<]+?>', ' ', text)


def _greeting_reply(subject_name):
    return (f"Assalomu alaykum! Men '{subject_name}' fani bo'yicha yordamchingizman. Istalgan mavzu "
            f"yoki tushuncha haqida yozing — o'qish materiallaridan tegishli ma'lumotni topib beraman.")


def _twin_context(profile, subject):
    """(weakest topic title, prompt line) from the Learner Twin, or None if it is off/empty."""
    from intelligence.twin import knowledge_map
    km = knowledge_map(profile, subject)
    items = (km or {}).get('items') or []
    if not items:
        return None
    measured = sorted((i for i in items if not i['is_estimate']), key=lambda i: i['mastery'])
    weak = [i for i in measured if i['mastery'] < 60]
    strong = [i for i in measured if i['mastery'] >= 80]
    unsure = [i for i in items if i['is_estimate']]
    parts = []
    if weak:
        parts.append('zaif: ' + ', '.join(f"'{i['title']}' (~{i['mastery']}%)" for i in weak[:3]))
    if strong:
        parts.append('kuchli: ' + ', '.join(f"'{i['title']}'" for i in strong[:3]))
    if unsure:
        parts.append("ma'lumot kam: " + ', '.join(f"'{i['title']}'" for i in unsure[:3]))
    from intelligence.diagnosis import error_hypotheses
    repeated = [h['topic'] for h in error_hypotheses(profile, subject) if h['kind'] == 'repeated_topic_errors']
    if repeated:
        parts.append("so'nggi paytda ko'p xato (sababi aniq emas, tekshirib ko'ring): "
                     + ', '.join(f"'{t}'" for t in repeated[:2]))
    focus = (weak or unsure or measured)[0]['title']
    return focus, ("O'quvchining bilim holati (test javoblaridan, taxminiy): " + '; '.join(parts)
                   + ". Javobni shu holatga moslang, lekin bilim darajasini o'zingiz baholamang.")


def _verified_explanation(words, subject):
    """Teacher-written or human-approved question explanation matching the message, with
    its source, or ''. Pending AI drafts are not verified and are never used here."""
    from tests_app.models import Question
    query = Q()
    for w in words:
        query |= Q(body__icontains=w)
    qs = Question.objects.filter(query, is_archived=False).exclude(explanation='')
    if subject:
        qs = qs.filter(subject=subject)
    q = qs.order_by('id').first()
    if q is None:
        return ''
    text = re.sub(r'\s+', ' ', _strip_html(q.explanation)).strip()[:420]
    return f"Savol #{q.id} uchun tasdiqlangan izoh: {text}"


def mentor_sources(lesson, context_snippet):
    """Human-readable provenance line for the answer (spec A §13 source-aware answers)."""
    if lesson is not None:
        return f"Manba: '{lesson.title}' darsi (IlmIldizi)."
    match = re.match(r'Savol #(\d+) uchun tasdiqlangan izoh', context_snippet or '')
    if match:
        return f"Manba: IlmIldizi savol #{match.group(1)} izohi."
    return "Manba: tasdiqlangan material topilmadi — javob AI bilimiga asoslangan, xato bo'lishi mumkin."


def _build_mentor_context(user_message, profile, subject):
    """Lesson-match + weak-topic lookup shared by build_mentor_reply (non-streaming
    fallback) and the streaming view — factored out so both build the exact same
    prompt instead of duplicating this logic."""
    msg_lower = user_message.lower()
    words = [w for w in re.findall(r"[\w']+", msg_lower) if len(w) > 3 and w not in STOPWORDS]

    matched_lesson = None
    if words:
        query = Q()
        for w in words:
            query |= Q(title__icontains=w) | Q(content__icontains=w)
        # Only published lessons count as verified material (RAG source, spec A §6).
        lesson_qs = Lesson.objects.filter(query, is_published=True).select_related('topic')
        if subject:
            lesson_qs = lesson_qs.filter(topic__subject=subject)
        matched_lesson = lesson_qs.first()

    context_snippet = ""
    weak_topic = ""
    if matched_lesson:
        snippet = _strip_html(matched_lesson.content).strip()
        snippet = re.sub(r'\s+', ' ', snippet)
        if len(snippet) > 420:
            snippet = snippet[:420].rsplit(' ', 1)[0] + "..."
        context_snippet = f"'{matched_lesson.title}' ({matched_lesson.topic.title}) darsi: {snippet}"
    elif words and (expl := _verified_explanation(words, subject)):
        context_snippet = expl
    if not matched_lesson and (twin_note := _twin_context(profile, subject)):
        # Learner Twin (validated answers, BKT) beats an AI-written weak-topic guess. Topic
        # names and bands only — no personal data goes into the prompt.
        weak_topic, note = twin_note
        context_snippet = f"{context_snippet}\n{note}".strip()
    elif not matched_lesson and not context_snippet:
        # No direct lesson match — personalize using the profile's real weak-topic history
        # within this subject.
        from tests_app.models import Attempt
        last_attempt = (Attempt.objects.filter(
            profile=profile, is_completed=True, ai_feedback__isnull=False)
            .exclude(ai_feedback__weak_topics__startswith="Yo'q"))
        if subject:
            last_attempt = last_attempt.filter(test__subject=subject)
        last_attempt = last_attempt.order_by('-completed_at').first()
        if last_attempt:
            weak_topic = last_attempt.ai_feedback.weak_topics.split(',')[0].strip()
            context_snippet = f"Foydalanuvchining so'nggi test natijasiga ko'ra kuchsiz mavzusi: '{weak_topic}'."

    return matched_lesson, context_snippet, weak_topic


def build_mentor_reply(user_message, profile, subject=None, allow_ai=True):
    """Builds a reply grounded in the real Lesson/Topic database and the profile's own
    weak-topic history, scoped to the subject the student is currently studying. When
    allow_ai is True and Groq is configured, an LLM answer is generated; otherwise (or on
    AI failure) it falls back to rule-based logic."""
    msg_lower = user_message.lower()
    subject_name = subject.name if subject else "tanlangan fan"

    if any(greet in msg_lower for greet in ['salom', 'assalomu', 'hello', 'hi ']):
        return _greeting_reply(subject_name)

    matched_lesson, context_snippet, weak_topic = _build_mentor_context(user_message, profile, subject)

    if allow_ai:
        user_prompt = f"Kontekst: {context_snippet}\n\nSavol: {user_message}" if context_snippet else user_message
        ai_reply = ask_groq([
            {"role": "system", "content": _mentor_system_prompt(subject_name)},
            {"role": "user", "content": user_prompt},
        ])
        if ai_reply:
            return ai_reply.strip() + '\n\n' + mentor_sources(matched_lesson, context_snippet)

    # Groq unavailable/unconfigured — fall back to the rule-based reply
    if matched_lesson:
        return (f"{context_snippet}\n\n"
                f"To'liq darsni O'qish bo'limida '{matched_lesson.topic.title}' mavzusidan ko'rishingiz mumkin.")

    if weak_topic:
        lesson = Lesson.objects.filter(topic__title__icontains=weak_topic).first()
        if lesson:
            return (f"Bu mavzu bo'yicha aniq materialni topa olmadim, lekin so'nggi testingiz natijalariga ko'ra "
                    f"'{weak_topic}' mavzusida ko'proq mashq qilishingiz kerak. '{lesson.title}' darsini "
                    f"O'qish bo'limida ko'rib chiqishni tavsiya qilaman.")
        return (f"Bu mavzu bo'yicha aniq materialni topa olmadim. So'nggi testingiz natijalariga ko'ra "
                f"'{weak_topic}' mavzusida ko'proq mashq qilishingizni tavsiya qilaman.")

    return (f"Bu mavzu bo'yicha o'qish materiallarida aniq moslik topa olmadim. Aniqroq kalit so'z bilan "
            f"qayta so'rab ko'ring, yoki '{subject_name}' fanidan bir test yeching — shunda sizning "
            f"kuchsiz mavzularingizga qarab tavsiya bera olaman.")

def seed_learning_if_needed():
    """Seeds default educational materials if none exist.

    Guards on Lesson (this app's own content), not Topic — the tests_app also creates
    Topic rows independently, and guarding on a resource shared between the two apps
    meant whichever app seeded first would permanently block the other from ever seeding.
    """
    if Lesson.objects.exists():
        return

    t1, _ = Topic.objects.get_or_create(title="O'rta asrlar tarixi", defaults={"slug": "orta-asrlar-tarixi", "category": "history", "order": 1, "icon_name": "book-open"})
    t2, _ = Topic.objects.get_or_create(title="Milliy sertifikat tayyorgarligi", defaults={"slug": "milly-sertifikat-tarix", "category": "certificate", "order": 2, "icon_name": "award"})
    t3, _ = Topic.objects.get_or_create(title="BBA Tarix imtihoni", defaults={"slug": "bba-tarix-tayyorlov", "category": "bba", "order": 3, "icon_name": "compass"})
    
    # Topic 1 Lessons
    l1 = Lesson.objects.create(topic=t1, title="Temuriylar davlatining tashkil topishi", content="<p>1370-yilda Amir Temur Movarounnahr hukmdori deb e'lon qilindi va u parokanda bekliklar o'rniga yirik markazlashgan davlat barpo etishga kirishdi. Uning poytaxti etib Samarqand shahri tanlandi. Keyinchalik Amir Temur ulkan imperiya yaratdi va ilm-fan, madaniyat hamda me'morchilikning mislsiz rivojlanishiga sharoit yaratib berdi.</p>", order=1)
    VideoLesson.objects.create(lesson=l1, title="Amir Temur hayoti va janglari", video_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ", duration_seconds=1455, order=1)
    AudioLesson.objects.create(lesson=l1, title="Temur tuzuklari va davlat boshqaruvi", audio_url="https://www.soundhelix.com/examples/mp3/SoundHelix-Song-1.mp3", duration_seconds=1115, order=1)
    Flashcard.objects.create(lesson=l1, front="Amir Temur nechanchi yilda Movarounnahr hukmdori bo'ldi?", back="1370-yilda")
    Flashcard.objects.create(lesson=l1, front="Amir Temur davlatining poytaxti qaysi shahar edi?", back="Samarqand shahri")

    l2 = Lesson.objects.create(topic=t1, title="Temuriylar davrida madaniy hayot", content="<p>Temuriylar davri Movarounnahr renessansi sifatida tanilgan. Bu davrda Ulug'bek rasadxonasi barpo etildi, astronomiya, matematika va geografiya fanlari yuksaldi. Shuningdek, Alisher Navoiy o'zining buyuk o'zbek asarlarini aynan shu davr yakunida yozdi.</p>", order=2)
    VideoLesson.objects.create(lesson=l2, title="Temuriylar renessansi va madaniyati", video_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ", duration_seconds=1115, order=1)
    AudioLesson.objects.create(lesson=l2, title="Ulug'bek rasadxonasi va ilmiy kashfiyotlar", audio_url="https://www.soundhelix.com/examples/mp3/SoundHelix-Song-2.mp3", duration_seconds=920, order=1)

    # Topic 2 Lessons
    l3 = Lesson.objects.create(topic=t2, title="Tarixiy manbashunoslik va arxeologiya", content="<p>Tarixiy manbalar ikki turga bo'linadi: yozma manbalar (barcha turdagi bitiklar, yilnomalar, hujjatlar) va moddiy manbalar (tangalar, uy-ro'zg'or buyumlari, arxeologik qazilmalar). Bular tarix fanining poydevori hisoblanadi.</p>", order=1)
    VideoLesson.objects.create(lesson=l3, title="Tarixiy manbalarni tasniflash", video_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ", duration_seconds=1200, order=1)
    AudioLesson.objects.create(lesson=l3, title="Arxeologik topilmalar ahamiyati", audio_url="https://www.soundhelix.com/examples/mp3/SoundHelix-Song-3.mp3", duration_seconds=900, order=1)

    # Topic 3 Lessons
    l4 = Lesson.objects.create(topic=t3, title="Jadidchilik harakati va ma'rifatparvarlar", content="<p>19-asr oxiri va 20-asr boshlarida Turkistonda jadidchilik harakati vujudga keldi. Ularning maqsadi yangi usuldagi maktablar ochish, milliy matbuotni rivojlantirish va millatni uyg'otish bo'lgan. Mahmudxo'ja Behbudiy, Abdulla Qodiriy va Fitrat ushbu oqimning yetakchilari bo'lgan.</p>", order=1)
    VideoLesson.objects.create(lesson=l4, title="Jadidlar jasorati va Turkiston jadidchiligi", video_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ", duration_seconds=1510, order=1)
    AudioLesson.objects.create(lesson=l4, title="Behbudiyning ijtimoiy-siyosiy faoliyati", audio_url="https://www.soundhelix.com/examples/mp3/SoundHelix-Song-4.mp3", duration_seconds=890, order=1)


def ensure_lesson_for_topic(topic: Topic) -> Lesson:
    """Mavzu uchun to'liq darslik va konspekt mavjudligini kafolatlaydi.
    Agar mavzuda darslik bo'lmasa, mavzuning cheat_sheet'i yoki savollari asosida
    batafsil o'quv konspekti va interaktiv flashcardlar yaratadi.
    """
    existing = topic.lessons.filter(is_published=True).first()
    if existing:
        return existing

    from core.models import TopicCheatSheet
    from tests_app.models import Question

    sheet = TopicCheatSheet.objects.filter(topic=topic).first()
    core_pills = list(sheet.core_pills) if sheet and sheet.core_pills else []
    exam_traps = list(sheet.exam_traps) if sheet and sheet.exam_traps else []
    visual_chain = list(sheet.visual_chain) if sheet and sheet.visual_chain else []

    # Agar cheat sheet hali generatsiya qilinmagan bo'lsa, mavzudagi savollar va variantlardan
    # darhol tezkor va ishonchli konspekt tuzamiz (Groq rate limitga tushmaslik uchun)
    if not core_pills:
        questions = list(Question.objects.filter(topic=topic, is_archived=False).prefetch_related('choices')[:8])
        for q in questions:
            correct_choice = next((c for c in q.choices.all() if c.is_correct), None)
            answer_text = correct_choice.text if correct_choice else getattr(q, 'reference_answer', '')
            if answer_text:
                core_pills.append({
                    'term': q.body[:50] + ('...' if len(q.body) > 50 else ''),
                    'definition': answer_text,
                })

    sections = []
    sections.append(f"""
    <div class="space-y-5">
      <div class="p-4 rounded-2xl bg-amber-500/[0.07] border border-amber-500/20">
        <h3 class="text-base font-bold text-amber-500 mb-1">📖 Mavzuning Qisqacha Mazmuni</h3>
        <p class="text-sm leading-relaxed text-foreground">
          Ushbu mavzu davlat ta'lim standarti va BMB (DTM) hamda Tarix Milliy Sertifikat imtihoni dasturiga kiritilgan bo'lib, unda <strong>{topic.title}</strong> bo'yicha eng muhim tayanch sanalar, tarixiy shaxslar, harbiy-siyosiy voqealar va madaniy meros jamlangan.
        </p>
      </div>
    """)

    if core_pills:
        pills_html = "".join([
            f"<li class='flex items-start gap-2 text-sm'><span class='text-amber-500 font-bold shrink-0'>•</span><div><strong class='text-foreground'>{p.get('term')}:</strong> <span class='text-muted-foreground'>{p.get('definition')}</span></div></li>"
            for p in core_pills
        ])
        sections.append(f"""
      <div class="space-y-2">
        <h3 class="text-base font-bold text-foreground flex items-center gap-2">
          <span>💡</span> Asosiy Tarixiy Sanalar va Tushunchalar
        </h3>
        <ul class="space-y-2.5 p-4 rounded-2xl bg-card border border-border/80">
          {pills_html}
        </ul>
      </div>
        """)

    if exam_traps:
        traps_html = "".join([
            f"""<li class='p-3 rounded-xl bg-destructive/10 border border-destructive/20 space-y-1 text-xs sm:text-sm'>
                <div class='flex items-center gap-1.5 text-rose-500 font-bold'>
                  <span>❌ Chalg'ituvchi fikr:</span> <span class='line-through text-rose-400'>{t.get('wrong')}</span>
                </div>
                <div class='flex items-center gap-1.5 text-emerald-500 font-bold'>
                  <span>✅ Aslida:</span> <span>{t.get('correct')}</span>
                </div>
                {f"<div class='text-xs text-muted-foreground pt-1 italic'>📌 Layfxak: {t.get('explanation')}</div>" if t.get('explanation') else ""}
            </li>"""
            for t in exam_traps
        ])
        sections.append(f"""
      <div class="space-y-2">
        <h3 class="text-base font-bold text-foreground flex items-center gap-2">
          <span>⚠️</span> BMB & Milliy Sertifikatda Eng Ko'p Uchraydigan Qopqonlar
        </h3>
        <ul class="space-y-2.5">
          {traps_html}
        </ul>
      </div>
        """)

    if visual_chain:
        chain_html = "".join([
            f"<li class='p-2.5 rounded-xl bg-muted/40 border border-border/60 text-xs sm:text-sm font-medium text-foreground flex items-center gap-2'><span class='size-6 rounded-full bg-primary/20 text-primary flex items-center justify-center font-bold text-xs shrink-0'>{i}</span><span>{step}</span></li>"
            for i, step in enumerate(visual_chain, 1)
        ])
        sections.append(f"""
      <div class="space-y-2">
        <h3 class="text-base font-bold text-foreground flex items-center gap-2">
          <span>⏱</span> Voqealar Xronologik Zanjiri
        </h3>
        <ol class="space-y-2">
          {chain_html}
        </ol>
      </div>
        """)

    sections.append("</div>")
    html_content = "\n".join(sections)

    lesson = Lesson.objects.create(
        topic=topic,
        title=topic.title,
        content=html_content,
        is_published=True,
        order=1,
    )

    # Interaktiv Flashcardlar
    if core_pills:
        for p in core_pills[:8]:
            Flashcard.objects.create(
                lesson=lesson,
                front=f"{p.get('term')} nima yoki qachon yuz bergan?",
                back=p.get('definition', ''),
            )

    return lesson







