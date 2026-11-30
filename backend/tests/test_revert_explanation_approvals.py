"""Undoing mistaken AI explanation approvals via the panel audit log."""
from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from panel.middleware import set_current_user
from tests_app import explanation_drafts as drafts

from .factories import make_question, make_user


class RevertExplanationApprovalsTests(TestCase):
    def setUp(self):
        self.admin, _ = make_user(username='boss')
        set_current_user(self.admin)
        self.addCleanup(set_current_user, None)
        self.q = make_question(body='Savol')
        self.q.explanation_draft, self.q.explanation_draft_status = 'AI izohi matni', drafts.PENDING
        self.q.save()
        drafts.approve(self.q)  # what the panel "Tasdiqlash" did

    def _run(self, *args):
        out = StringIO()
        call_command('revert_explanation_approvals', '--days', '2', *args, stdout=out)
        self.q.refresh_from_db()
        return out.getvalue()

    def test_dry_run_lists_without_changing(self):
        out = self._run()
        self.assertIn(f'q{self.q.pk} | boss', out)
        self.assertIn('would revert (dry run, add --apply): 1', out)
        self.assertEqual(self.q.explanation, 'AI izohi matni')

    def test_apply_moves_explanation_back_to_pending_draft(self):
        self._run('--apply')
        self.assertEqual((self.q.explanation, self.q.explanation_draft, self.q.explanation_draft_status),
                         ('', 'AI izohi matni', drafts.PENDING))
        self.assertIn('would revert (dry run, add --apply): 0', self._run())  # nothing left to revert

    def test_explanation_edited_after_approval_is_kept(self):
        self.q.explanation = 'Ekspert yozgan izoh'
        self.q.save()
        self.assertIn('skipped: 1', self._run('--apply'))
        self.assertEqual(self.q.explanation, 'Ekspert yozgan izoh')

    def test_user_filter(self):
        self.assertIn('0, skipped: 0', self._run('--user', 'someone-else'))
