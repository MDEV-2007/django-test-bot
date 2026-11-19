"""Copy the chosen option onto answers saved before selection snapshots existed (M4).

Run once after deploying migration 0041_answer_selection_snapshot; safe to re-run (only
answers without a snapshot are touched, and only that new column is written). Grades,
scores and selections are never changed. The copy reflects the option as it is when this
runs ("taken": "backfill"); an option edited earlier than that cannot be recovered.
"""
from django.core.management.base import BaseCommand

from tests_app.models import AttemptAnswer
from tests_app.selection import snapshot_for_answer


class Command(BaseCommand):
    help = "Eski javoblarga tanlangan variant nusxasini yozadi (M4)."

    def add_arguments(self, parser):
        parser.add_argument('--batch', type=int, default=1000)

    def handle(self, *args, batch, **options):
        done, last = 0, 0
        while True:
            answers = list(
                AttemptAnswer.objects.filter(selection_snapshot__isnull=True, pk__gt=last)
                .exclude(selected_choice__isnull=True, grouped_option__isnull=True)
                .select_related('selected_choice', 'grouped_option', 'question')
                .order_by('pk')[:batch]
            )
            if not answers:
                break
            for answer in answers:
                snap = snapshot_for_answer(answer, taken='backfill')
                AttemptAnswer.objects.filter(pk=answer.pk, selection_snapshot__isnull=True).update(
                    selection_snapshot=snap
                )
            done += len(answers)
            last = answers[-1].pk
        self.stdout.write(f"{done} ta javobga variant nusxasi yozildi.")
