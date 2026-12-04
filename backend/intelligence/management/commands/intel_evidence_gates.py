"""Check Phase 5 evidence gates for advanced models (CDM, DKT, 3PL).

    python manage.py intel_evidence_gates
"""
import json

from django.core.management.base import BaseCommand
from django.utils import timezone

from intelligence.advanced_models import check_evidence_gates


class Command(BaseCommand):
    help = "Phase 5 evidence gate holatlarini tekshirish."

    def handle(self, *args, **opts):
        now = timezone.now()
        self.stdout.write(f'== {now:%F %T} intel_evidence_gates')

        gates = check_evidence_gates()
        for component, status in gates.items():
            ready = status['ready']
            icon = 'READY' if ready else 'NOT READY'
            self.stdout.write(f'\n--- {component.upper()}: {icon} ---')
            self.stdout.write(json.dumps(
                {k: v for k, v in status.items() if k != 'details'},
                indent=1, default=str))
            if status.get('details'):
                self.stdout.write(f'details: {json.dumps(status["details"], indent=1, default=str)}')

        self.stdout.write(f'\n== {timezone.now():%F %T} done')
