"""Grant / revoke a subject reviewer.

    python manage.py intel_reviewer add USERNAME "Tarix"
    python manage.py intel_reviewer remove USERNAME "Tarix"
    python manage.py intel_reviewer list
"""
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError

from tests_app.models import Subject

from intelligence.models import SubjectReviewer


class Command(BaseCommand):
    help = "Fan tekshiruvchisini qo'shish/olib tashlash."

    def add_arguments(self, parser):
        parser.add_argument('action', choices=['add', 'remove', 'list'])
        parser.add_argument('username', nargs='?')
        parser.add_argument('subject', nargs='?')

    def handle(self, *args, action, username, subject, **opts):
        if action == 'list':
            for r in SubjectReviewer.objects.select_related('user', 'subject').order_by('subject__name'):
                self.stdout.write(f'{r.subject.name}: {r.user.username}')
            return
        user = User.objects.filter(username=username).first()
        subj = Subject.objects.filter(name=subject).first()
        if user is None or subj is None:
            raise CommandError('Unknown user or subject')
        if action == 'add':
            SubjectReviewer.objects.get_or_create(user=user, subject=subj)
        else:
            SubjectReviewer.objects.filter(user=user, subject=subj).delete()
        self.stdout.write(f'{action}: {username} -> {subject}')
