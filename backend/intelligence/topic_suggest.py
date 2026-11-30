"""AI topic suggestions for untagged questions (Knowledge Graph tagging).

The LLM only proposes: it picks one number from the subject's approved topic list (or
none). A suggestion becomes Question.topic only when an admin accepts it, so AI never
writes skill mapping on its own (spec rule: AI does not change authoritative data).
"""
import os
import time

from django.db import transaction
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


def topics_for(subject):
    return list(Topic.objects.filter(subject=subject).order_by('order', 'id'))


def candidates(subject):
    """Untagged, active, non-AI-graded questions of the subject without any suggestion yet."""
    return (Question.objects.filter(subject=subject, topic__isnull=True, is_archived=False,
                                    topic_suggestion__isnull=True)
            .exclude(question_type__in=AI_GRADED_TYPES).order_by('id'))


def suggest_for(question, topics, ask=None):
    """The suggested Topic or None (AI unavailable, unsure, or answered outside the list)."""
    if ask is None:
        from core.ai_client import ask_groq_json as ask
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
    model_name = os.environ.get('GROQ_MODEL', 'groq')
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
            Question.objects.filter(pk=suggestion.question_id, topic__isnull=True).update(topic=final)
            suggestion.final_topic = final
            suggestion.status = TopicSuggestion.ACCEPTED
        elif action == 'reject':
            suggestion.status = TopicSuggestion.REJECTED
        else:
            raise ValueError("action 'accept' yoki 'reject'")
        suggestion.reviewed_at = timezone.now()
        suggestion.reviewed_by = user
        suggestion.save(update_fields=['final_topic', 'status', 'reviewed_at', 'reviewed_by'])
