"""Subject adapters (spec A §7): what differs per subject, read from the approved taxonomy
files — assessment strategy, error taxonomy, mastery threshold, activity types, AI
instructions and content validation rules. Unknown subjects get DEFAULT."""
import json
from functools import lru_cache
from pathlib import Path

DEFAULT = {
    'assessment': '', 'error_taxonomy': [], 'activities': ['sprint', 'revision', 'loop'],
    'mastery': {'low_mastery': 0.6}, 'ai_instructions': '', 'validation': {'allow_cyrillic': False},
}


@lru_cache(maxsize=1)
def _all():
    out = {}
    for f in (Path(__file__).resolve().parent / 'data').glob('taxonomy_*.json'):
        data = json.loads(f.read_text(encoding='utf-8'))
        if 'adapter' in data:
            out[data['subject']] = {**DEFAULT, **data['adapter']}
    return out


def adapter_for(subject):
    """subject: Subject instance, name, or None."""
    name = getattr(subject, 'name', subject)
    return _all().get(name, DEFAULT)
