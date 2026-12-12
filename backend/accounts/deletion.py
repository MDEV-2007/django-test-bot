"""O'quvchi o'z akkauntini o'chirishi (bizness.md 14.2, docs/data-retention.md).

O'chirish = anonimlashtirish: shaxsni aniqlaydigan maydonlar tozalanadi, akkaunt bloklanadi va
barcha tokenlar bekor qilinadi. Pul tarixi (to'lovlar, ledgerlar, kreditlar) va test natijalari
anonim qator sifatida qoladi — moliyaviy hisobot va reyting yaxlitligi uchun. Qaytarib bo'lmaydi.
"""
from django.db import transaction
from django.utils import timezone

CONFIRM_WORD = "O'CHIRISH"
ANON = "[o'chirilgan]"


class DeletionError(Exception):
    pass


def delete_account(user, password='', confirm=''):
    from b2b_ads.models import AdTeamMember, StudentLeadSubmission
    from tests_app.models import MockRegistration
    from .models import Profile
    from .tokens import revoke_user_tokens

    confirm = (confirm or '').strip().upper()
    for ch in ('‘', '’', 'ʻ', 'ʼ', '`'):  # o' / o‘ / oʻ — klaviaturaga qarab
        confirm = confirm.replace(ch, "'")
    if confirm != CONFIRM_WORD:
        raise DeletionError(f"Tasdiqlash uchun \"{CONFIRM_WORD}\" deb yozing.")
    if user.has_usable_password() and not user.check_password(password or ''):
        raise DeletionError("Parol noto'g'ri.")
    profile = Profile.objects.filter(user=user).first()
    if user.is_staff or user.is_superuser or (profile and (profile.is_superadmin or profile.role == 'teacher')):
        raise DeletionError("Admin va o'qituvchi akkauntlari admin orqali o'chiriladi.")
    from core.models import EducationCenter
    if EducationCenter.objects.filter(owner=user).exists():
        raise DeletionError("Sizda o'quv markazi bor — avval markazni admin orqali yoping.")

    with transaction.atomic():
        user.username = f"deleted_{user.pk}"
        user.first_name = user.last_name = user.email = ''
        user.is_active = False
        user.set_unusable_password()
        user.save()
        if profile:
            for field, value in {
                'telegram_id': None, 'telegram_username': '', 'google_id': None, 'avatar_url': '',
                'referral_code': None, 'biography': '', 'region': '', 'district': '', 'school': '',
                'target_university': '', 'target_faculty': '',
            }.items():
                if hasattr(profile, field):
                    setattr(profile, field, value)
            profile.save()
            profile.following_links.all().delete()
            profile.follower_links.all().delete()
            StudentLeadSubmission.objects.filter(student_profile=profile).update(
                full_name=ANON, phone_number='', telegram_username='', weakest_topics='',
                predicted_dtm_score='', note='')
            MockRegistration.objects.filter(profile=profile).update(full_name=ANON, phone='', region='')
            # Ildiz AI free text (chat, notes, goals) is personal; plans hold only task rows.
            from tutor.models import TutorConversation, TutorMemory, TutorMessage, TutorProfile
            TutorConversation.objects.filter(profile=profile).delete()
            TutorMessage.objects.filter(profile=profile).delete()
            TutorMemory.objects.filter(profile=profile).delete()
            TutorProfile.objects.filter(profile=profile).delete()
        AdTeamMember.objects.filter(user=user).delete()
        if profile:
            # EduIntelligence ham bu o'quvchining analitik qatorlarini o'chirishi uchun.
            from eduexport.models import record_deletion
            record_deletion(profile.pk, 'self_service')
    revoke_user_tokens(user)
    from b2b_ads.advertiser import audit
    audit(None, 'delete', 'User', user.pk, f"deleted_{user.pk}", {'self_service': True,
                                                                  'at': timezone.now().isoformat()})
    return True
