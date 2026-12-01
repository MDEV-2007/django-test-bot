"""Subject adapters (spec A §7)."""
from django.test import SimpleTestCase

from intelligence.adapters import adapter_for
from learning.services import _mentor_system_prompt
from tests_app.explanation_drafts import clean_draft


class AdapterTests(SimpleTestCase):
    def test_every_subject_has_an_adapter(self):
        for name in ('Tarix', 'Ona tili', 'Matematika', 'Biologiya', 'Rus tili', 'Ingliz tili'):
            a = adapter_for(name)
            self.assertTrue(a['assessment'] and a['error_taxonomy'] and a['ai_instructions'], name)

    def test_values_and_default(self):
        self.assertTrue(adapter_for('Rus tili')['validation']['allow_cyrillic'])
        self.assertFalse(adapter_for('Tarix')['validation']['allow_cyrillic'])
        self.assertEqual(adapter_for('Matematika')['mastery']['low_mastery'], 0.65)
        self.assertEqual(adapter_for('Unknown')['error_taxonomy'], [])
        self.assertEqual(adapter_for(None)['error_taxonomy'], [])

    def test_russian_drafts_no_longer_rejected(self):
        text = 'Правильный ответ: городом, потому что после глагола гордиться нужен творительный падеж.'
        self.assertIsNone(clean_draft(text))
        self.assertEqual(clean_draft(text, allow_cyrillic=True), text)

    def test_mentor_prompt_has_subject_instructions(self):
        self.assertIn('qadamlarga', _mentor_system_prompt('Matematika'))
        self.assertNotIn('qadamlarga', _mentor_system_prompt('Tarix'))
