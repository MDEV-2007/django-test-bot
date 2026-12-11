"""AI topic suggestions for untagged questions (Knowledge Graph tagging).

The LLM only proposes: it picks one number from the subject's approved topic list (or
none). A suggestion becomes Question.topic only when an admin accepts it, so AI never
writes skill mapping on its own (spec rule: AI does not change authoritative data).

Exception, chosen by the owner while no subject experts exist: `autotag` applies a topic
without review only when two independent runs (topic list in different orders) agree.
Such rows are marked with AUTO_PREFIX in model_name and `revert_autotags` undoes them all.
"""
import logging
import os
import random
import time

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.html import strip_tags

from learning.models import Topic
from tests_app.models import Question

from .models import TopicSuggestion

AI_GRADED_TYPES = ('open_written', 'writing_task')
# Groq on_demand tier allows 8000 tokens/min and one suggestion prompt is ~1.6k tokens,
# so ~5 requests/min; without pacing the 6th request gets 429 and the run stops early.
PACE_SECONDS = 13
SYSTEM_PROMPT = (
    "Siz O'zbekiston maktab o'quv dasturini yaxshi biladigan metodistsiz. Test savoli va mavzular "
    "ro'yxati beriladi. Savol qaysi bitta mavzuga tegishli ekanini aniqlang. Faqat JSON qaytaring: "
    '{"topic": <ro\'yxatdagi raqam>} yoki ishonchingiz komil bo\'lmasa {"topic": null}.'
)

logger = logging.getLogger(__name__)


def umbrella_ids(subject):
    """Old coarse topics listed as "umbrella" in the subject's taxonomy file: never offered
    to the AI, and their questions are re-tag candidates."""
    import json
    from pathlib import Path
    titles = []
    for f in (Path(__file__).resolve().parent / 'data').glob('taxonomy_*.json'):
        data = json.loads(f.read_text(encoding='utf-8'))
        if data.get('subject') == subject.name:
            titles += data.get('umbrella', [])
    return list(Topic.objects.filter(subject=subject, title__in=titles).values_list('id', flat=True))


def topics_for(subject):
    return list(Topic.objects.filter(subject=subject).exclude(id__in=umbrella_ids(subject))
                .order_by('order', 'id'))


def _retaggable(subject):
    return Q(topic__isnull=True) | Q(topic_id__in=umbrella_ids(subject))


def candidates(subject):
    """Untagged (or umbrella-tagged), active, non-AI-graded questions without a suggestion yet."""
    return (Question.objects.filter(_retaggable(subject), subject=subject, is_archived=False,
                                    topic_suggestion__isnull=True)
            .exclude(question_type__in=AI_GRADED_TYPES).order_by('id'))


def suggest_for(question, topics, ask=None):
    """The suggested Topic or None (AI unavailable, unsure, or answered outside the list)."""
    if ask is None:
        from django.conf import settings
        from core.ai_client import ask_groq_json

        def ask(messages, **kw):
            return ask_groq_json(messages, model=_current_model(), **kw)
    sets = '; '.join(question.test_sets.filter(is_random=False).values_list('title', flat=True)[:3])
    options = '; '.join(strip_tags(c.text) for c in question.choices.all())[:600]
    listing = '\n'.join(f"{i}. {t.title}" + (f" ({t.description})" if t.description else '')
                        for i, t in enumerate(topics, start=1))
    reply = ask([
        {'role': 'system', 'content': SYSTEM_PROMPT},
        {'role': 'user', 'content': (f"Mavzular:\n{listing}\n\n"
                                     f"Test to'plami: {sets or '-'}\n"
                                     f"Savol: {strip_tags(question.body)[:900]}\n"
                                     f"Variantlar: {options or '-'}")},
    ], temperature=0.1, timeout=20)
    number = reply.get('topic') if isinstance(reply, dict) else None
    if isinstance(number, bool) or not isinstance(number, int) or not 1 <= number <= len(topics):
        return None
    return topics[number - 1]


def generate(subject, limit, ask=None, max_failures=3, pace=PACE_SECONDS, sleep=time.sleep):
    """Suggest topics for up to `limit` questions, `pace` seconds apart (provider rate
    limit). Stops after `max_failures` consecutive misses. Returns (suggested, skipped)."""
    topics = topics_for(subject)
    if not topics:
        return 0, 0
    model_name = _model_label()
    suggested = skipped = failures = 0
    for i, question in enumerate(candidates(subject).prefetch_related('choices')[:limit]):
        if i and pace:
            sleep(pace)
        topic = suggest_for(question, topics, ask=ask)
        if topic is None:
            skipped += 1
            failures += 1
            if failures >= max_failures:
                break
            continue
        failures = 0
        _, created = TopicSuggestion.objects.get_or_create(
            question=question, defaults={'suggested_topic': topic, 'model_name': model_name[:80]})
        suggested += created
    return suggested, skipped


def review(suggestion, action, user, topic=None):
    """accept (optionally with a corrected topic) or reject a pending suggestion."""
    if suggestion.status != TopicSuggestion.PENDING:
        raise ValueError('already reviewed')
    with transaction.atomic():
        if action == 'accept':
            final = topic or suggestion.suggested_topic
            if final.subject_id != suggestion.question.subject_id:
                raise ValueError("mavzu boshqa fanga tegishli")
            # Only fill an empty topic: never overwrite one set meanwhile by a teacher.
            q = Question.objects.filter(_retaggable(final.subject), pk=suggestion.question_id)
            suggestion.previous_topic_id = q.values_list('topic_id', flat=True).first()
            q.update(topic=final)
            suggestion.final_topic = final
            suggestion.status = TopicSuggestion.ACCEPTED
        elif action == 'reject':
            suggestion.status = TopicSuggestion.REJECTED
        else:
            raise ValueError("action 'accept' yoki 'reject'")
        suggestion.reviewed_at = timezone.now()
        suggestion.reviewed_by = user
        suggestion.save(update_fields=['final_topic', 'previous_topic', 'status', 'reviewed_at', 'reviewed_by'])


AUTO_PREFIX = 'auto:'


def autotag(subject, limit, apply=False, ask=None, pace=PACE_SECONDS, sleep=time.sleep, max_failures=3):
    return list(iter_autotag(subject, limit, apply=apply, ask=ask, pace=pace, sleep=sleep,
                             max_failures=max_failures))


# GROQ_TAGGING_MODEL may list several models ("a,b"): each has its own daily quota, so a
# run moves to the next one when the current one stops answering.
_active = {'index': 0}


def _models():
    """Tagging models, minus those learners' chat/explain fall back to: the nightly job
    used to drain their daily token quota before morning traffic (audit AI-01). If every
    listed model is shared, keep the list (tagging still works) and say so in the log."""
    from django.conf import settings
    from core.ai_models import text_chain
    listed = [m.strip() for m in (settings.GROQ_TAGGING_MODEL or '').split(',') if m.strip()]
    shared = set(text_chain('chat')) | set(text_chain('explain'))
    own = [m for m in listed if m not in shared]
    if listed and not own:
        logger.warning('GROQ_TAGGING_MODEL only lists learner models %s; tagging shares their quota', listed)
    return own or listed


def _current_model():
    models = _models()
    return models[min(_active['index'], len(models) - 1)] if models else None


def _model_label():
    return _current_model() or os.environ.get('GROQ_MODEL', 'groq')


def iter_autotag(subject, limit, apply=False, ask=None, pace=PACE_SECONDS, sleep=time.sleep, max_failures=3):
    """Ask twice per question (second time with the topic list shuffled, so position bias
    can't make both runs agree by accident). With apply=True an agreed topic is set on the
    question (only if still empty) and recorded as an accepted TopicSuggestion with
    model_name 'auto:<model>'. Returns rows (question, first, second, applied)."""
    topics = topics_for(subject)
    if not topics:
        return []
    _active['index'] = 0
    model_name = (AUTO_PREFIX + _model_label())[:80]
    calls = misses = 0
    done = 0
    for question in candidates(subject).prefetch_related('choices').iterator(chunk_size=200):
        if done >= limit:
            return
        if not strip_tags(question.body or '').strip():
            continue  # image-only question: nothing for the AI to read, not a provider failure
        done += 1
        answers = []
        for order in (topics, random.Random(question.id).sample(topics, len(topics))):
            if calls and pace:
                sleep(pace)
            calls += 1
            answers.append(suggest_for(question, order, ask=ask))
        first, second = answers
        applied = False
        if apply and first is not None and first == second:
            with transaction.atomic():
                applied = bool(Question.objects.filter(_retaggable(subject), pk=question.pk).update(topic=first))
                if applied:
                    TopicSuggestion.objects.create(
                        question=question, suggested_topic=first, final_topic=first,
                        previous_topic_id=question.topic_id,
                        status=TopicSuggestion.ACCEPTED, model_name=model_name, reviewed_at=timezone.now())
        yield question, first, second, applied
        # Both runs empty = provider not answering (usually the daily token limit): stop
        # instead of burning the rest of the batch on 429s.
        misses = misses + 1 if first is None and second is None else 0
        if misses >= max_failures:
            if _active['index'] + 1 >= len(_models()):
                return
            _active['index'] += 1  # this model's quota looks spent: continue on the next one
            model_name = (AUTO_PREFIX + _model_label())[:80]
            misses = 0


def revert_autotags(subject=None):
    """Undo every auto-applied topic (a topic changed since then is kept). Returns count."""
    qs = TopicSuggestion.objects.filter(model_name__startswith=AUTO_PREFIX, status=TopicSuggestion.ACCEPTED)
    if subject is not None:
        qs = qs.filter(question__subject=subject)
    reverted = 0
    with transaction.atomic():
        for s in qs.select_related('question'):
            reverted += Question.objects.filter(pk=s.question_id, topic=s.final_topic).update(
                topic_id=s.previous_topic_id)
            s.delete()
    return reverted
