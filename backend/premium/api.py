"""JSON API mirroring premium/views.py for the Next.js frontend — see accounts/api.py for
the overall JWT-API pattern. payment_screenshot_api additionally accepts the JWT as a
`?token=` query param (see config/ws_auth.py for the same pattern on WebSockets) because a
plain <img src="..."> request from the browser can't attach an Authorization header."""
import logging
import time

from django.conf import settings
from django.db import IntegrityError
from django.http import FileResponse, Http404
from PIL import Image, UnidentifiedImageError
from rest_framework.decorators import api_view, permission_classes
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import ensure_profile_for_user
from .models import Payment, SubscriptionPlan
from .entitlements import credit_summary, plan_on_sale, plans_on_sale, pro_unlocks_all_mocks
from .services import (ALLOWED_IMAGE_FORMATS, clean_receipt_id, receipt_already_used, seed_plans_if_needed,
                       validate_screenshot)

logger = logging.getLogger(__name__)


def _students_total():
    """Marketing uchun HAQIQIY son (bizness.md 21.1: soxta raqam yo'q). 100 gacha pastga
    yaxlitlanadi va 10 daqiqa keshlanadi."""
    from django.core.cache import cache
    from accounts.models import Profile
    n = cache.get('premium_students_total')
    if n is None:
        n = Profile.objects.filter(role='student', user__is_active=True).count()
        cache.set('premium_students_total', n, 600)
    return n - n % 100 if n >= 100 else n


@api_view(['GET'])
@permission_classes([AllowAny])
def public_plans_api(request):
    """Tariflar ro'yxati — KIRMAGAN foydalanuvchi uchun (landing sahifasi).

    Nega alohida endpoint: `plans_api` foydalanuvchining o'z holatini ham qaytaradi
    (`is_premium`, obuna muddati) va shuning uchun autentifikatsiya talab qiladi.
    Landing sahifasi esa ochiq — u yerda faqat narxlar kerak.

    Nega umuman API orqali: narxlar ilgari landing sahifasida QO'LDA yozilgan edi va
    tariflar o'zgargach eskirib qoldi — sayt 25 000 so'mga "barcha video va audio
    darslar"ni va'da qilib turaverdi. Endi manba bitta: premium/plan_catalog.py."""
    seed_plans_if_needed()
    plans = plans_on_sale(SubscriptionPlan.objects.filter(is_active=True))
    return Response({
        'plans': [{
            'id': p.id, 'plan_type': p.plan_type, 'name': p.name, 'description': p.description,
            'price': str(p.price), 'duration_days': p.duration_days, 'features': p.features,
            'monthly_mock_credits': p.monthly_mock_credits,
        } for p in plans],
    })


@api_view(['GET'])
def plans_api(request):
    seed_plans_if_needed()
    plans = plans_on_sale(SubscriptionPlan.objects.filter(is_active=True))
    profile = request.user.profile
    return Response({
        'plans': [{
            'id': p.id, 'plan_type': p.plan_type, 'name': p.name, 'description': p.description,
            'price': str(p.price), 'duration_days': p.duration_days, 'features': p.features,
            'monthly_mock_credits': p.monthly_mock_credits,
        } for p in plans],
        'is_premium': profile.is_premium,
        'has_active_premium_lessons': profile.has_active_premium_lessons,
        'premium_mock_test_unlocked': profile.premium_mock_test_unlocked,
        'premium_expires_at': profile.premium_expires_at,
        'pro_unlocks_all_mocks': pro_unlocks_all_mocks(profile),
        'students_total': _students_total(),
        'mock_credits': credit_summary(profile),
    })


class CheckoutAPI(APIView):
    parser_classes = [MultiPartParser]

    def post(self, request, plan_id):
        profile = ensure_profile_for_user(request.user)
        try:
            plan = SubscriptionPlan.objects.get(id=plan_id, is_active=True)
        except SubscriptionPlan.DoesNotExist:
            return Response({'error': 'Reja topilmadi.'}, status=404)
        if not plan_on_sale(plan):
            return Response({'error': "Bu tarif hozir sotuvda emas."}, status=403)

        screenshot = request.FILES.get('screenshot')
        if not screenshot:
            return Response({'error': "Iltimos, to'lov skrinshotini yuklang."}, status=400)

        error, safe_ext = validate_screenshot(screenshot)
        if error:
            return Response({'error': error}, status=400)

        error, receipt_id = clean_receipt_id(request.data.get('receipt_id'))
        if error:
            return Response({'error': error}, status=400)
        if receipt_already_used(receipt_id):
            return Response({'error': "Bu chek raqami bilan to'lov allaqachon yuborilgan."}, status=409)

        screenshot.name = f"payment_{profile.id}_{int(time.time())}.{safe_ext}"
        target_test = self._target_test(plan, request.data.get('test'))
        amount = target_test.price if (target_test and target_test.price is not None) else plan.price
        try:
            payment = Payment.objects.create(
                profile=profile, plan=plan, amount=amount, status='pending', source='web',
                screenshot=screenshot, test=target_test, provider_transaction_id=receipt_id,
            )
        except IntegrityError:  # parallel so'rov xuddi shu chek bilan
            return Response({'error': "Bu chek raqami bilan to'lov allaqachon yuborilgan."}, status=409)
        if target_test:
            from tests_app.models import MockRegistration
            MockRegistration.objects.filter(profile=profile, test=target_test).update(payment=payment)
        if False:
            dict(
        )
        try:
            from telegrambot.payment_review import send_payment_review_notification
            send_payment_review_notification(payment)
        except Exception as e:
            logger.exception("send_payment_review_notification xatosi: %s", e)
        return Response({'payment_id': payment.id})

    @staticmethod
    def _target_test(plan, test_id):
        """Mock test tarifi bitta testni ochadi — o'quvchi qaysi test kartasidan
        kelganini shu yerda bog'laymiz. Boshqa tariflarda test bog'lanmaydi."""
        if plan.plan_type != 'mock_test' or not test_id:
            return None
        from tests_app.models import TestSet
        return TestSet.objects.filter(id=test_id, is_premium=True).first()

    def get(self, request, plan_id):
        try:
            plan = SubscriptionPlan.objects.get(id=plan_id, is_active=True)
        except SubscriptionPlan.DoesNotExist:
            return Response({'error': 'Reja topilmadi.'}, status=404)
        target = self._target_test(plan, request.GET.get('test'))
        amount = target.price if (target and target.price is not None) else plan.price
        return Response({
            'plan': {'id': plan.id, 'name': plan.name, 'price': str(amount)},
            # Mock test tarifida qaysi test sotib olinayotgani aniq ko'rsatiladi.
            'test': {'id': target.id, 'title': target.title, 'price': str(amount)} if target else None,
            'card_number': settings.PREMIUM_CARD_NUMBER,
            'card_holder': settings.PREMIUM_CARD_HOLDER,
        })


class ParentCheckoutAPI(APIView):
    """Ota-ona uchun to'lov sahifasi: akkauntga kirmasdan, imzolangan havola orqali.

    GET  — kim uchun, qaysi tarif, qancha va qaysi kartaga to'lash.
    POST — chek skrinshoti; to'lov o'quvchining profiliga `pending` bo'lib tushadi va
           oddiy to'lovlar kabi admin tasdiqlaydi."""
    permission_classes = [AllowAny]
    authentication_classes = []
    parser_classes = [MultiPartParser]
    MAX_OPEN_PAYMENTS = 3

    @staticmethod
    def _resolve(token):
        from .services import read_parent_checkout_token
        resolved = read_parent_checkout_token(token)
        # Sotuvdan olingan tarifga eski havola orqali ham to'lov qilinmasin.
        return resolved if resolved and plan_on_sale(resolved[1]) else None

    def get(self, request, token):
        resolved = self._resolve(token)
        if not resolved:
            return Response({'error': "Havola eskirgan yoki noto'g'ri. Farzandingizdan yangi havola so'rang."}, status=404)
        profile, plan = resolved
        # Faqat ism va familiyaning bosh harfi — havola begona qo'lga tushsa ham ortiqcha ma'lumot chiqmasin.
        first = profile.user.first_name or profile.user.username
        last = (profile.user.last_name or '')[:1]
        return Response({
            'student_name': f"{first} {last}." if last else first,
            'plan': {'name': plan.name, 'price': str(plan.price), 'duration_days': plan.duration_days},
            'card_number': settings.PREMIUM_CARD_NUMBER,
            'card_holder': settings.PREMIUM_CARD_HOLDER,
        })

    def post(self, request, token):
        resolved = self._resolve(token)
        if not resolved:
            return Response({'error': "Havola eskirgan yoki noto'g'ri."}, status=404)
        profile, plan = resolved
        # Ochiq endpoint: bir o'quvchiga cheksiz kutilayotgan to'lov yaratib bo'lmasin.
        if Payment.objects.filter(profile=profile, status='pending').count() >= self.MAX_OPEN_PAYMENTS:
            return Response({'error': "Bu o'quvchi uchun tekshirilayotgan to'lovlar bor. Tasdiqlanishini kuting."}, status=429)

        screenshot = request.FILES.get('screenshot')
        if not screenshot:
            return Response({'error': "Iltimos, to'lov skrinshotini yuklang."}, status=400)
        error, safe_ext = validate_screenshot(screenshot)
        if error:
            return Response({'error': error}, status=400)

        error, receipt_id = clean_receipt_id(request.data.get('receipt_id'))
        if error:
            return Response({'error': error}, status=400)
        if receipt_already_used(receipt_id):
            return Response({'error': "Bu chek raqami bilan to'lov allaqachon yuborilgan."}, status=409)

        screenshot.name = f"payment_{profile.id}_parent_{int(time.time())}.{safe_ext}"
        try:
            payment = Payment.objects.create(
                profile=profile, plan=plan, amount=plan.price, status='pending', source='web',
                screenshot=screenshot, admin_note="Ota-ona to'lovi (havola orqali)",
                provider_transaction_id=receipt_id,
            )
        except IntegrityError:
            return Response({'error': "Bu chek raqami bilan to'lov allaqachon yuborilgan."}, status=409)
        try:
            from telegrambot.payment_review import send_payment_review_notification
            send_payment_review_notification(payment)
        except Exception as e:
            logger.exception("send_payment_review_notification xatosi: %s", e)
        return Response({'ok': True})


def _payment_payload(payment):
    return {
        'id': payment.id, 'plan_name': payment.plan.name, 'amount': str(payment.amount),
        'test_title': payment.test.title if payment.test_id else None,
        'status': payment.status, 'created_at': payment.created_at, 'reviewed_at': payment.reviewed_at,
        'admin_note': payment.admin_note,
    }


@api_view(['GET'])
def payment_status_api(request, payment_id):
    try:
        payment = Payment.objects.select_related('plan', 'test').get(id=payment_id, profile__user=request.user)
    except Payment.DoesNotExist:
        return Response({'error': 'Topilmadi.'}, status=404)
    return Response(_payment_payload(payment))


@api_view(['GET'])
def my_payments_api(request):
    profile = ensure_profile_for_user(request.user)
    payments = Payment.objects.select_related('plan', 'test').filter(profile=profile)
    return Response({'results': [_payment_payload(p) for p in payments]})


class PaymentScreenshotAPI(APIView):
    """Oddiy header-JWT autentifikatsiya. Ilgari rasm <img src> bilan yuklangani uchun JWT
    `?token=` sifatida URL'da yuborilardi; endi frontend uni header bilan blob qilib oladi."""
    permission_classes = [IsAuthenticated]

    def get(self, request, payment_id):
        user = request.user

        payment = Payment.objects.filter(id=payment_id).select_related('profile__user').first()
        if not payment:
            raise Http404
        is_owner = payment.profile.user_id == user.id
        is_staff = user.is_staff or getattr(getattr(user, 'profile', None), 'is_superadmin', False)
        if not (is_owner or is_staff) or not payment.screenshot:
            raise Http404

        fh = payment.screenshot.open('rb')
        try:
            with Image.open(fh) as img:
                img.verify()
            fh.seek(0)
            with Image.open(fh) as img:
                fmt = img.format
            fh.seek(0)
        except (UnidentifiedImageError, OSError, ValueError):
            fh.seek(0)
            return FileResponse(fh, as_attachment=True, filename='screenshot.bin')

        safe_type = ALLOWED_IMAGE_FORMATS.get(fmt)
        if not safe_type:
            return FileResponse(fh, as_attachment=True, filename='screenshot.bin')
        return FileResponse(fh, content_type=safe_type[1])
