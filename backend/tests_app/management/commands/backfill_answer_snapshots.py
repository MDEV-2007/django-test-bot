"""Copy the chosen option onto answers saved before selection snapshots existed (M4).

Run once after deploying migration 0041_answer_selection_snapshot; safe to re-run and to
interrupt (only answers without a snapshot are touched, and only that new column is
written). Grades, scores and selections are never changed. The copy reflects the option
as it is when this runs ("taken": "backfill"); an option edited earlier than that cannot
be recovered.

Work is done per option, not per answer: one snapshot is built per option and written to
its answers in UPDATEs of at most --batch rows (short transactions, few row locks).

    manage.py backfill_answer_snapshots --dry-run        # counts only, writes nothing
    manage.py backfill_answer_snapshots --limit 20       # a small first batch (20 options)
    manage.py backfill_answer_snapshots                  # everything
"""
from django.core.management.base import BaseCommand

from tests_app.models import AnswerOption, AttemptAnswer, GroupOption
from tests_app.selection import _choice_snapshot, _group_snapshot


class Command(BaseCommand):
    help = "Eski javoblarga tanlangan variant nusxasini yozadi (M4)."

    def add_arguments(self, parser):
        parser.add_argument('--batch', type=int, default=2000, help='Answers per UPDATE.')
        parser.add_argument('--limit', type=int, default=0,
                            help='Stop after this many options (0 = all). For a first test run.')
        parser.add_argument('--dry-run', action='store_true', help='Only count; write nothing.')

    def handle(self, *args, batch, limit, dry_run, **options):
        pending = AttemptAnswer.objects.filter(selection_snapshot__isnull=True)
        choice_ids = list(
            pending.filter(selected_choice__isnull=False)
            .values_list('selected_choice_id', flat=True).distinct().order_by('selected_choice_id')
        )
        group_pairs = list(
            pending.filter(grouped_option__isnull=False)
            .values_list('grouped_option_id', 'question__correct_group_option_id')
            .distinct().order_by('grouped_option_id')
        )
        self.stdout.write(
            f"Kutilmoqda: {pending.exclude(selected_choice__isnull=True, grouped_option__isnull=True).count()} "
            f"ta javob, {len(choice_ids)} ta variant, {len(group_pairs)} ta guruh varianti."
        )
        if dry_run:
            self.stdout.write("--dry-run: hech narsa yozilmadi.")
            return

        filled = processed = 0
        for option_id in choice_ids:
            if limit and processed >= limit:
                break
            option = AnswerOption.objects.filter(pk=option_id).first()
            if option is not None:
                snap = _choice_snapshot(option, 'backfill')
                filled += self._fill(pending.filter(selected_choice_id=option_id), snap, batch)
            processed += 1
            self._progress(processed, filled)
        for option_id, correct_id in group_pairs:
            if limit and processed >= limit:
                break
            option = GroupOption.objects.filter(pk=option_id).first()
            if option is not None:
                snap = _group_snapshot(option, correct_id, 'backfill')
                answers = pending.filter(grouped_option_id=option_id,
                                         question__correct_group_option_id=correct_id)
                filled += self._fill(answers, snap, batch)
            processed += 1
            self._progress(processed, filled)
        self.stdout.write(f"{filled} ta javobga variant nusxasi yozildi ({processed} ta variant).")

    @staticmethod
    def _fill(answers, snap, batch):
        filled = 0
        while True:
            ids = list(answers.values_list('pk', flat=True).order_by('pk')[:batch])
            if not ids:
                return filled
            # Re-check NULL: an option edit or a new answer may have written one meanwhile.
            filled += AttemptAnswer.objects.filter(
                pk__in=ids, selection_snapshot__isnull=True,
            ).update(selection_snapshot=snap)

    def _progress(self, processed, filled):
        if processed % 200 == 0:
            self.stdout.write(f"  ... {processed} ta variant, {filled} ta javob")
