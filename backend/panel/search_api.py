"""Global search for the panel's Ctrl+K palette: a few matches per kind, each with the panel page
it opens. A number also matches IDs exactly (user, test, payment)."""
from django.contrib.auth.models import User
from django.db.models import Q
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from accounts.panel_scopes import has_scope
from accounts.permissions import IsSuperAdmin
from learning.models import Lesson
from premium.models import Payment
from tests_app.models import Subject, TestSet

PER_KIND = 5


def _users(q, num):
    cond = (Q(username__icontains=q) | Q(first_name__icontains=q) | Q(last_name__icontains=q)
            | Q(email__icontains=q) | Q(profile__telegram_username__icontains=q))
    if num is not None:
        cond |= Q(pk=num) | Q(profile__telegram_id=str(num))
    rows = User.objects.filter(cond).select_related('profile').order_by('-date_joined')[:PER_KIND]
    out = []
    for u in rows:
        p = getattr(u, 'profile', None)
        name = ' '.join(x for x in (u.first_name, u.last_name) if x) or u.username
        sub = [p.get_role_display() if p else '', f'@{p.telegram_username}' if p and p.telegram_username else u.username]
        out.append({'id': u.id, 'title': name, 'subtitle': ' · '.join(s for s in sub if s), 'href': f'/panel/users/{u.id}'})
    return out


def _tests(q, num):
    cond = Q(title__icontains=q) | (Q(pk=num) if num is not None else Q(pk__in=[]))
    rows = TestSet.objects.filter(cond).select_related('subject').order_by('-created_at')[:PER_KIND]
    return [{'id': t.id, 'title': t.title, 'subtitle': t.subject.name if t.subject else 'Test',
             'href': f'/panel/tests/{t.id}'} for t in rows]


def _payments(q, num):
    cond = Q(profile__user__username__icontains=q) | (Q(pk=num) if num is not None else Q(pk__in=[]))
    rows = Payment.objects.filter(cond).select_related('profile__user', 'plan').order_by('-created_at')[:PER_KIND]
    return [{'id': p.id, 'title': f"To'lov #{p.id} · {p.profile.user.username}",
             'subtitle': f'{p.get_status_display()} · {p.amount:,.0f} so\'m'.replace(',', ' '),
             'href': f'/panel/payments/{p.id}'} for p in rows]


def _lessons(q, num):
    rows = Lesson.objects.filter(title__icontains=q).order_by('-created_at')[:PER_KIND]
    return [{'id': lesson.id, 'title': lesson.title, 'subtitle': 'Dars', 'href': f'/panel/lessons/{lesson.id}'}
            for lesson in rows]


def _subjects(q, num):
    rows = Subject.objects.filter(name__icontains=q).order_by('name')[:PER_KIND]
    return [{'id': s.id, 'title': s.name, 'subtitle': 'Fan', 'href': f'/panel/subjects/{s.id}'} for s in rows]


GROUPS = (
    ('users', 'Foydalanuvchilar', _users, 'users'),
    ('tests', 'Testlar', _tests, 'content'),
    ('payments', "To'lovlar", _payments, 'finance'),
    ('lessons', 'Darslar', _lessons, 'content'),
    ('subjects', 'Fanlar', _subjects, 'content'),
)


@api_view(['GET'])
@permission_classes([IsSuperAdmin])
def search_api(request):
    q = request.query_params.get('q', '').strip()[:100]
    if len(q) < 2:
        return Response({'q': q, 'groups': []})
    num = int(q.lstrip('#')) if q.lstrip('#').isdigit() else None
    groups = []
    profile = request.user.profile
    for key, label, fn, scope in GROUPS:
        if not has_scope(profile, scope):
            continue
        items = fn(q, num)
        if items:
            groups.append({'key': key, 'label': label, 'items': items})
    return Response({'q': q, 'groups': groups})
