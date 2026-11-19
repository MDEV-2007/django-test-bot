"""Tugagan urinishdagi javobni odam o'qiydigan matnga aylantiradi.

Natijalar sahifasi har bir savol uchun ikki qatorni ko'rsatadi: "sizning javobingiz" va
"to'g'ri javob". Ilgari bu faqat variantli savollar uchun to'ldirilgan edi, shuning uchun
CEFR testining bo'shliqli, TRUE/FALSE va moslashtirish savollari natijalar sahifasida
bo'sh chiqardi — o'quvchi qayerda xato qilganini ko'rmasdi. Shu modul har bir tur uchun
javobni matnga aylantiradi.

MUHIM: bu yerdagi hech narsa test TUGAMASDAN oldin chaqirilmasligi kerak — to'g'ri
javoblar shu funksiyalar orqali ochiladi.
"""
from ..models import Question
from ..versioning import graded_revision


def _joined(values):
    return ', '.join(v for v in values if v)


def describe_answer(answer):
    """`{'your_answer': str, 'correct_answer': str}` — ikkalasi ham odam o'qiydigan matn."""
    question = answer.question
    qtype = question.question_type

    graded = graded_revision(answer)  # the key the answer was graded against, if it changed
    if qtype in Question.SINGLE_ANSWER_TYPES:
        options = graded['options'] if graded and graded.get('options') is not None else [
            {'text': c.text, 'is_correct': c.is_correct} for c in question.choices.all()]
        return {
            'your_answer': answer.chosen_option_text,  # snapshot survives option edits (M4)
            'correct_answer': _joined(o['text'] for o in options if o['is_correct']),
        }

    if qtype == 'grouped_item':
        correct = question.correct_group_option
        correct_text = f"{correct.label}) {correct.text}" if correct else ''
        if graded and graded.get('group_options'):
            old = next((o for o in graded['group_options']
                        if o['id'] == graded.get('correct_group_option_id')), None)
            correct_text = f"{old['label']}) {old['text']}" if old else correct_text
        return {
            'your_answer': answer.chosen_option_text,
            'correct_answer': correct_text,
        }

    if qtype in Question.TEXT_INPUT_TYPES:
        # Bo'shliq va TRUE/FALSE/NOT GIVEN — bir nechta maqbul javob bo'lishi mumkin,
        # hammasi ko'rsatiladi ("forest / the forest").
        return {
            'your_answer': answer.text_answer,
            'correct_answer': ' / '.join(
                graded['accepted'] if graded and graded.get('accepted') is not None
                else [a.text for a in question.accepted_answers.all()]),
        }

    if qtype == 'matching':
        submitted = answer.matching_data or {}
        pairs = [p for p in question.matching_pairs.all() if p.left_key]
        return {
            'your_answer': _joined(f"{p.left_key}→{submitted[p.left_key]}"
                                   for p in pairs if submitted.get(p.left_key)),
            'correct_answer': _joined(f"{p.left_key}→{p.right_key}" for p in pairs),
        }

    if qtype == 'open_written':
        sub_qs = list(question.sub_questions.all())
        if sub_qs:
            submitted = answer.open_answers or {}
            grading = answer.open_grading or {}
            items = []
            for sq in sub_qs:
                ans_text = submitted.get(sq.label, '')
                g = grading.get(sq.label)
                status = ""
                if g:
                    status = " ✓" if g.get('is_correct') else " ✗"
                items.append(f"{sq.label}) {ans_text or '(javob yo`q)'}{status}")
            return {
                'your_answer': _joined(items),
                'correct_answer': _joined(f"{sq.label}) {sq.reference_answer}" for sq in sub_qs),
            }
        return {'your_answer': answer.text_answer, 'correct_answer': question.reference_answer}

    if qtype == 'writing_task':
        # Writing "to'g'ri javob"ga ega emas — o'quvchi matni va (baholatgan bo'lsa)
        # AI bahosi alohida `writing` blokida qaytadi.
        return {'your_answer': answer.text_answer, 'correct_answer': ''}

    return {'your_answer': '', 'correct_answer': ''}


def writing_payload(answer):
    """Writing topshirig'i uchun natijalar sahifasidagi baho bloki (baholanmagan bo'lsa None)."""
    if answer.question.question_type != 'writing_task':
        return None
    if answer.ai_score is None:
        return {'reviewed': False}
    return {
        'reviewed': True,
        'overall': answer.ai_score,
        'level': answer.ai_level,
        **(answer.open_grading or {}),
    }


def section_label(question):
    """Savol qaysi partdan ekani — natijalar ro'yxatini bo'limlarga ajratish uchun."""
    section = question.section
    if section is None:
        return None
    return {
        'skill': section.skill,
        'skill_label': section.get_skill_display(),
        'part_number': section.part_number,
        'title': section.title,
    }
