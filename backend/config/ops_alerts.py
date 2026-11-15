"""Operations alerts: forward Sentry webhooks to the owner's Telegram.

This uses a SEPARATE "ops" bot (OPS_TELEGRAM_BOT_TOKEN / OPS_TELEGRAM_CHAT_ID), not the
student-facing bot, so an outage, block or token rotation of one never silences the other.

Sentry calls POST /api/ops/sentry-webhook/<OPS_SENTRY_WEBHOOK_TOKEN>/. The token lives in
the URL because Sentry's plain WebHooks plugin cannot sign requests; it is compared in
constant time and an unknown token gets the same 404 as a missing route.

The endpoint accepts the payload shapes Sentry sends (legacy WebHooks plugin, Internal
Integration "event_alert" and "issue" resources) and only ever forwards a short summary:
title, project, level, culprit and the link. Nothing else from the event is relayed.
"""
import hmac
import json
import logging

import requests
from django.conf import settings
from django.http import Http404, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

logger = logging.getLogger(__name__)

TELEGRAM_TIMEOUT = 5  # seconds; Sentry gives up on slow webhooks and retries
MAX_FIELD = 300


def send_ops_message(text):
    """Send `text` to the ops chat. Never raises; returns True on success."""
    token = getattr(settings, 'OPS_TELEGRAM_BOT_TOKEN', '')
    chat_id = getattr(settings, 'OPS_TELEGRAM_CHAT_ID', '')
    if not token or not chat_id:
        logger.warning('ops alert skipped: OPS_TELEGRAM_BOT_TOKEN/OPS_TELEGRAM_CHAT_ID not set')
        return False
    try:
        resp = requests.post(
            f'https://api.telegram.org/bot{token}/sendMessage',
            data={'chat_id': chat_id, 'text': text, 'disable_web_page_preview': 'true'},
            timeout=TELEGRAM_TIMEOUT,
        )
        if resp.status_code != 200:
            logger.warning('ops alert failed: telegram status %s', resp.status_code)
            return False
        return True
    except requests.RequestException as exc:
        logger.warning('ops alert failed: %s', exc.__class__.__name__)
        return False


def _clip(value):
    text = str(value or '').strip()
    return text if len(text) <= MAX_FIELD else text[:MAX_FIELD - 1] + '…'


def summarize_sentry_payload(payload):
    """Pull title/project/level/culprit/url out of any supported Sentry payload."""
    data = payload.get('data') if isinstance(payload.get('data'), dict) else {}
    event = data.get('event') or payload.get('event') or {}
    issue = data.get('issue') or {}
    if not isinstance(event, dict):
        event = {}
    if not isinstance(issue, dict):
        issue = {}

    title = (event.get('title') or issue.get('title') or payload.get('message')
             or event.get('message') or 'Sentry alert')
    issue_project = issue.get('project') if isinstance(issue.get('project'), dict) else {}
    raw_project = payload.get('project')
    project = (payload.get('project_name') or payload.get('project_slug')
               or (raw_project if isinstance(raw_project, str) else '')
               or issue_project.get('slug') or '')
    level = event.get('level') or issue.get('level') or payload.get('level') or ''
    culprit = event.get('culprit') or issue.get('culprit') or payload.get('culprit') or ''
    url = (event.get('web_url') or issue.get('web_url') or issue.get('permalink')
           or payload.get('url') or '')
    action = payload.get('action') or ''
    rule = data.get('triggered_rule') or ''
    return {
        'title': _clip(title), 'project': _clip(project), 'level': _clip(level),
        'culprit': _clip(culprit), 'url': _clip(url), 'action': _clip(action),
        'rule': _clip(rule),
    }


def format_sentry_message(summary):
    level = summary['level'].upper() if summary['level'] else 'ERROR'
    lines = [f"🚨 Sentry · {level}" + (f" · {summary['project']}" if summary['project'] else '')]
    lines.append(summary['title'])
    if summary['culprit']:
        lines.append(f"📍 {summary['culprit']}")
    if summary['rule']:
        lines.append(f"Rule: {summary['rule']}")
    if summary['url']:
        lines.append(summary['url'])
    return '\n'.join(lines)


@csrf_exempt
@require_POST
def sentry_webhook(request, token):
    expected = getattr(settings, 'OPS_SENTRY_WEBHOOK_TOKEN', '')
    if not expected or not hmac.compare_digest(token.encode(), expected.encode()):
        raise Http404()

    # Sentry's install/uninstall handshakes carry no event; acknowledge and stop.
    resource = request.headers.get('Sentry-Hook-Resource', '')
    if resource == 'installation':
        return HttpResponse(status=204)

    try:
        payload = json.loads(request.body or b'{}')
    except (ValueError, UnicodeDecodeError):
        return HttpResponse(status=400)
    if not isinstance(payload, dict):
        return HttpResponse(status=400)

    # Issue webhooks fire on every state change; only "created" is worth a ping.
    if resource == 'issue' and payload.get('action') not in ('created', None):
        return HttpResponse(status=204)

    send_ops_message(format_sentry_message(summarize_sentry_payload(payload)))
    # Always 204 once authenticated: a Telegram hiccup must not make Sentry retry-storm.
    return HttpResponse(status=204)
