"""The one place that knows AI model names, which task uses which model, and prices.

Callers ask for a task ('chat', 'explain', 'plan', 'vision', 'stt'); .env may name a
preferred model per task (config/settings.py GROQ_MODEL_*), tried before the shared
GROQ_MODEL / GROQ_FALLBACK_MODELS chain. Nothing outside this module and settings should
spell a model name.
"""
import json
import logging

from django.conf import settings

logger = logging.getLogger(__name__)

# Groq retired these; a stale .env value is never sent.
DEPRECATED_GROQ_MODELS = {
    'llama-3.3-70b-versatile',
    'llama-3.1-70b-versatile',
    'llama3-70b-8192',
    'llama3-8b-8192',
    'mixtral-8x7b-32768',
}
DEFAULT_GROQ_FALLBACKS = ['qwen/qwen3.8-27b', 'openai/gpt-oss-120b']

TASK_SETTINGS = {
    'chat': 'GROQ_MODEL_CHAT',
    'explain': 'GROQ_MODEL_EXPLAIN',
    'plan': 'GROQ_MODEL_PLAN',
    'tagging': 'GROQ_TAGGING_MODEL',
    'vision': 'GROQ_VISION_MODEL',
    'stt': 'GROQ_STT_MODEL',
}
# Tasks that need a special model: no fallback to the text chain.
DEDICATED_TASKS = {'vision', 'stt'}

# shortcut: one blended estimate (old Groq 70B list price) for models without an
# AI_MODEL_PRICES entry; set real prices in .env when cost reports must be exact.
DEFAULT_PRICE = (0.59, 0.79)


def task_models(task):
    """Preferred models for a task from settings ('' -> [])."""
    raw = getattr(settings, TASK_SETTINGS.get(task, ''), '') if task else ''
    return [m.strip() for m in (raw or '').split(',') if m.strip() and m.strip() not in DEPRECATED_GROQ_MODELS]


def task_available(task):
    """A dedicated task works only when its model is configured (and a key exists)."""
    return bool(settings.GROQ_API_KEY and task_models(task))


def text_chain(task=None):
    """Ordered, de-duplicated candidates: task preference, GROQ_MODEL, fallbacks."""
    base = (settings.GROQ_MODEL or '').strip()
    if not base or base in DEPRECATED_GROQ_MODELS:
        base = DEFAULT_GROQ_FALLBACKS[0]
    fallbacks = getattr(settings, 'GROQ_FALLBACK_MODELS', None) or DEFAULT_GROQ_FALLBACKS
    ordered = []
    for m in [*task_models(task), base, *fallbacks]:
        m = (m or '').strip()
        if m and m not in ordered and m not in DEPRECATED_GROQ_MODELS:
            ordered.append(m)
    return ordered


def _prices():
    try:
        return {k: tuple(v) for k, v in json.loads(settings.AI_MODEL_PRICES or '{}').items()}
    except (ValueError, TypeError, AttributeError):
        logger.warning('AI_MODEL_PRICES is not valid JSON; using the default estimate')
        return {}


def cost_usd(model, prompt_tokens, completion_tokens):
    p_in, p_out = _prices().get(model, DEFAULT_PRICE)
    return round((prompt_tokens * p_in + completion_tokens * p_out) / 1_000_000, 6)
