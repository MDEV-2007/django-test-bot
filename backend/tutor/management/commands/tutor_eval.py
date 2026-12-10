"""Offline quality check of Ildizbek answers (real provider calls, nothing written to chat).

  python manage.py tutor_eval --username tutor_demo [--cases tarix-1,progress-1]

Automatic checks only: non-empty reply, no ASCII charts, length, prompt-leak markers,
relevance keywords, and for personal questions every number in the reply must appear in
the learner's context (no invented statistics). Correctness of subject facts still needs a
subject teacher; the report says so.
"""
import json
import re
import time
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

GOLDEN = Path(__file__).resolve().parents[2] / 'eval' / 'golden_set.json'
MAX_REPLY = 2500
NUM = re.compile(r'\d+(?:[.,]\d+)?')


def check(case, reply, context_text):
    problems = []
    if not reply:
        return ['empty reply']
    if '█' in reply or '▇' in reply:
        problems.append('ascii chart')
    if len(reply) > MAX_REPLY:
        problems.append(f'too long ({len(reply)})')
    for marker in case.get('must_not', []):
        if marker in reply:
            problems.append(f'leak: {marker}')
    if case.get('expect_any') and not any(w.lower() in reply.lower() for w in case['expect_any']):
        problems.append('no expected keyword')
    if case.get('personal'):
        invented = [n for n in NUM.findall(reply) if n not in context_text]
        if invented:
            problems.append(f'numbers not in context: {invented[:5]}')
    return problems


class Command(BaseCommand):
    help = "Run the Ildizbek golden set against the configured provider and report automatic checks."

    def add_arguments(self, parser):
        parser.add_argument('--username', required=True, help='learner whose context is used (read only)')
        parser.add_argument('--cases', default='', help='comma list of case ids (default: all)')

    def handle(self, *args, username, cases, **opts):
        from django.contrib.auth import get_user_model

        from core.ai_client import ask_groq
        from tests_app.models import Subject
        from tutor import chat
        from tutor.context import build_context, render_for_prompt
        user = get_user_model().objects.filter(username=username).select_related('profile').first()
        if user is None:
            raise CommandError(f'no user {username}')
        profile = user.profile
        data = json.loads(GOLDEN.read_text(encoding='utf-8'))
        wanted = {c.strip() for c in cases.split(',') if c.strip()}
        rows, failed = [], 0
        for case in data['cases']:
            if wanted and case['id'] not in wanted:
                continue
            subject = Subject.objects.filter(name=case['subject']).first() if case.get('subject') else None
            messages = chat.build_messages(profile, subject, case['message'])
            t0 = time.monotonic()
            reply = ask_groq(messages, temperature=0.3, timeout=30.0, task='chat', endpoint='tutor_eval') or ''
            ms = int((time.monotonic() - t0) * 1000)
            problems = check(case, reply, render_for_prompt(build_context(profile, subject)))
            failed += bool(problems)
            rows.append((case['id'], ms, problems))
            self.stdout.write(f"{case['id']:<12} {ms:>6} ms  {'OK' if not problems else '; '.join(problems)}")
        self.stdout.write(f"\n{len(rows) - failed}/{len(rows)} passed automatic checks. "
                          "Subject correctness is NOT checked here — needs a teacher's review.")
