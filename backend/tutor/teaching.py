"""Teaching Intelligence: which way to explain, chosen from the learner's own data.

Pure rules over Learner Twin state, the latest mistake hypothesis and the learner's stated
preference. Nothing here writes or calls the LLM; the chosen strategy becomes one prompt
block. A strategy that did not work for this learner (a failed knowledge check) is skipped
next time; one that worked is remembered as a visible, deletable 'strategy' note.
"""
from intelligence.twin import mastery_label

STRATEGIES = {
    'simple': ("Sodda tushuntirish",
               "USLUB — Sodda: kundalik so'zlar bilan, qisqa gaplarda, bitta asosiy fikrni tushuntir. "
               "Atamani ishlatsang, darhol oddiy so'z bilan izohla."),
    'step_by_step': ("Bosqichma-bosqich",
                     "USLUB — Bosqichma-bosqich: mavzuni 3-4 raqamlangan qadamga bo'l, har qadam oldingisiga "
                     "tayansin. Har qadam oxirida bir gapli xulosa ber."),
    'socratic': ("Sokratik savollar",
                 "USLUB — Sokratik: javobni darhol aytma, bitta yo'naltiruvchi savol ber va o'quvchi o'zi "
                 "topishiga yordam ber. Bir javobda bittadan ortiq savol berma."),
    'example': ("Misollar bilan",
                "USLUB — Misol orqali: avval 1-2 aniq misol (yechimi bilan) ko'rsat, keyin undan qoidani chiqar. "
                "O'xshash tushunchalarni bir-biridan farqlovchi misol keltir."),
    'analogy': ("O'xshatish orqali",
                "USLUB — O'xshatish: tushunchani o'quvchiga tanish hayotiy narsaga o'xshatib tushuntir, keyin "
                "o'xshatish qayerda to'g'ri kelmasligini ayt."),
    'guided': ("Birga yechish",
               "USLUB — Yo'naltirilgan yechim: bitta masalani birga yech — har qadamda o'quvchi nima qilishi "
               "kerakligini ayt va nega shunday ekanini izohla."),
    'exam': ("Imtihon uslubi",
             "USLUB — Imtihon: test formatidagi tipik tuzoqlarni, tez tekshirish usulini va vaqtni tejash "
             "maslahatini ber."),
    'revision': ("Takrorlash",
                 "USLUB — Takrorlash: o'quvchi buni avval bilgan. Asosiy qoidalarni qisqa eslat, eng ko'p "
                 "unutiladigan joyni ta'kidla va bitta qisqa eslatma-mashq ber."),
}
FALLBACK_ORDER = ('step_by_step', 'example', 'analogy', 'simple', 'guided', 'socratic')
MODE_STRATEGY = {'teacher': 'step_by_step', 'socratic': 'socratic', 'exam': 'exam'}
STYLE_STRATEGY = {'simple': 'simple', 'detailed': 'step_by_step', 'examples': 'example'}
MISTAKE_STRATEGY = {'confused_concepts': 'example', 'not_understood': 'step_by_step',
                    'forgotten': 'revision', 'careless': 'socratic', 'time_pressure': 'exam',
                    'weak_prerequisite': 'step_by_step'}

LOW_CONFIDENCE = 0.4
FORGOT_FROM, FORGOT_DROP = 0.7, 0.15


def label(key):
    return STRATEGIES[key][0]


def prompt_block(key):
    return STRATEGIES[key][1]


def choose_strategy(p_mastery=None, confidence=None, recall=None, mistake=None, style='', failed=(),
                    mode=None, remembered=None):
    """(strategy_key, reason). All inputs optional; missing data means a cautious default."""
    failed = set(failed)

    def pick(key, reason):
        if key not in failed:
            return key, reason
        for alt in FALLBACK_ORDER:
            if alt not in failed:
                return alt, f"{reason}; avvalgi usul ({label(key)}) ish bermadi, boshqasi tanlandi"
        return 'simple', reason

    if mode in MODE_STRATEGY:
        return pick(MODE_STRATEGY[mode], "o'quvchi tanlagan rejim")
    if remembered in STRATEGIES:
        return pick(remembered, "bu mavzuda avval ish bergan usul")
    measured = p_mastery is not None and confidence is not None and confidence >= LOW_CONFIDENCE
    if measured and recall is not None and p_mastery >= FORGOT_FROM and p_mastery - recall >= FORGOT_DROP:
        return pick('revision', f"avval {mastery_label(p_mastery)} bilgan, unutish xavfi bor")
    if mistake in MISTAKE_STRATEGY:
        return pick(MISTAKE_STRATEGY[mistake], "so'nggi xatoning ehtimoliy sababiga mos")
    if not measured:
        if style in STYLE_STRATEGY:
            return pick(STYLE_STRATEGY[style], "o'quvchi tanlagan tushuntirish uslubi")
        return pick('simple', "bu mavzu bo'yicha ma'lumot kam")
    if p_mastery < 0.4:
        return pick('step_by_step', f"o'zlashtirish {mastery_label(p_mastery)}")
    if p_mastery < 0.6:
        return pick('guided', f"o'zlashtirish {mastery_label(p_mastery)}")
    if p_mastery >= 0.8:
        return pick('socratic', "mavzu yaxshi o'zlashtirilgan — o'zi fikrlashga undash")
    if style in STYLE_STRATEGY:
        return pick(STYLE_STRATEGY[style], "o'quvchi tanlagan tushuntirish uslubi")
    return pick('example', f"o'zlashtirish {mastery_label(p_mastery)}")


def remembered_strategy(profile, topic_title):
    """Strategy key from a 'strategy' note about this topic, if any."""
    prefix = f"{topic_title}:"
    for note in profile.tutor_memories.filter(kind='strategy', text__startswith=prefix)[:3]:
        for key, (name, _) in STRATEGIES.items():
            if f"«{name}»" in note.text:
                return key
    return None


def remember_strategy(profile, topic_title, key):
    """System note (visible and deletable in the tutor memory) when a strategy worked."""
    from .chat import MAX_MEMORY_NOTES
    from .context import bust
    from .models import TutorMemory
    text = f"{topic_title}: «{label(key)}» usuli bilan yaxshi tushundi"[:300]
    qs = TutorMemory.objects.filter(profile=profile)
    if qs.filter(kind='strategy', text__startswith=f"{topic_title}:").exists():
        qs.filter(kind='strategy', text__startswith=f"{topic_title}:").update(text=text)
    elif qs.count() < MAX_MEMORY_NOTES:
        TutorMemory.objects.create(profile=profile, kind='strategy', source='system', text=text)
    bust(profile.pk)


def for_message(profile, subject, message, mode=None, mistakes=()):
    """Strategy for a chat question: the measured topic the message names, else general."""
    from intelligence.models import LearnerSkillState
    from intelligence.twin import TWIN_VERSION, is_enabled, recall_mastery
    from django.utils import timezone

    from .context import tutor_settings
    if mode == 'quick':
        return None
    text = message.lower()
    state = None
    if is_enabled():
        qs = LearnerSkillState.objects.filter(profile=profile, model_version=TWIN_VERSION).select_related('topic')
        if subject is not None:
            qs = qs.filter(topic__subject=subject)
        # Longest title first, so "Amir Temur davlati" wins over "Amir Temur".
        for s in sorted(qs[:200], key=lambda s: -len(s.topic.title)):
            if s.topic.title and s.topic.title.lower() in text:
                state = s
                break
    mistake = next((m.get('category') for m in mistakes
                    if state is None or m.get('topic') == state.topic.title), None)
    key, reason = choose_strategy(
        p_mastery=state.p_mastery if state else None, confidence=state.confidence if state else None,
        recall=recall_mastery(state, timezone.now()) if state else None, mistake=mistake,
        style=tutor_settings(profile).explanation_style, mode=mode,
        remembered=remembered_strategy(profile, state.topic.title) if state else None)
    return {'key': key, 'label': label(key), 'reason': reason,
            'topic': state.topic.title if state else None}
