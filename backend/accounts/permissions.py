"""Role-based access control for the Super Admin (/panel/) and Teacher (/teacher/) panels.

Provides both function-view decorators (the codebase is predominantly function-based) and
CBV mixins. A logged-out user is sent to the login page; a logged-in user with the wrong
role gets a styled 403 page (rendered directly with status=403 so it looks the same whether
DEBUG is on or off), not Django's default traceback/forbidden screen."""
from functools import wraps

from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import redirect_to_login
from django.http import JsonResponse
from django.utils.cache import add_never_cache_headers


def _profile(user):
    return getattr(user, 'profile', None)


def is_last_active_superadmin(user):
    """True if `user` is an active super admin and no OTHER active super admin exists.
    Used to block the actions (delete / block / role-demote) that would otherwise leave
    the platform with zero people able to reach the Super Admin panel."""
    from django.contrib.auth.models import User
    from django.db.models import Q

    if not user.is_active:
        return False
    profile = _profile(user)
    is_sa = user.is_superuser or (profile is not None and profile.role == 'superadmin')
    if not is_sa:
        return False
    others = (User.objects.filter(is_active=True)
              .filter(Q(is_superuser=True) | Q(profile__role='superadmin'))
              .exclude(pk=user.pk))
    return not others.exists()


def _forbidden(request):
    # Django endi faqat backend — 403 sahifasi shablon emas, JSON javob.
    resp = JsonResponse({'detail': "Bu bo'limga ruxsatingiz yo'q."}, status=403)
    add_never_cache_headers(resp)
    return resp


def _no_store(response):
    """Marks a privileged-panel response as non-cacheable (Cache-Control: no-store, ...).
    Without this, a browser can serve a cached admin/teacher page from its back-forward
    cache after the user logs out — leaking data on shared devices."""
    add_never_cache_headers(response)
    return response


def superadmin_required(view_func):
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        profile = _profile(request.user)
        if profile is None or not profile.is_superadmin:
            return _forbidden(request)
        return _no_store(view_func(request, *args, **kwargs))
    return _wrapped


def teacher_required(view_func):
    """Teacher panel access. A superadmin is allowed in too (they simply see only the
    content they themselves created, thanks to the created_by scoping) — harmless, and it
    lets an admin preview the teacher experience."""
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        profile = _profile(request.user)
        if profile is None or not (profile.is_teacher or profile.is_superadmin):
            return _forbidden(request)
        return _no_store(view_func(request, *args, **kwargs))
    return _wrapped


class _RoleRequiredMixin(LoginRequiredMixin):
    role_check = None  # name of the Profile boolean property to require

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        profile = _profile(request.user)
        if profile is None or not self._passes(profile):
            return _forbidden(request)
        return _no_store(super().dispatch(request, *args, **kwargs))

    def _passes(self, profile):
        raise NotImplementedError


class SuperAdminRequiredMixin(_RoleRequiredMixin):
    def _passes(self, profile):
        return profile.is_superadmin


class TeacherRequiredMixin(_RoleRequiredMixin):
    def _passes(self, profile):
        return profile.is_teacher or profile.is_superadmin


# ---- DRF permission classes for the Next.js JWT API (accounts/api.py, teacher/api.py,
# panel/api.py) — same role checks as above, just returning 401/403 JSON instead of a
# redirect/rendered 403 page, since there's no Django session or template response here.
from rest_framework.permissions import BasePermission  # noqa: E402


class IsTeacher(BasePermission):
    message = "Faqat o'qituvchilar uchun."

    def has_permission(self, request, view):
        profile = _profile(request.user)
        return bool(profile and (profile.is_teacher or profile.is_superadmin))


class IsSuperAdminNoMFA(BasePermission):
    """Rol tekshiruvi (MFA'siz). O'zi FAQAT panel MFA endpointlarida ishlatiladi (status/enroll/
    verify/lock): ular MFA'dan oldin chaqiriladi, aks holda admin MFA'ni o'ta olmay qulflanadi.

    Superadmin hamma joyga kiradi. Panel xodimi (Profile.panel_scopes) faqat
    accounts/panel_scopes.py ruxsat bergan yo'l va metodlarga kiradi; qolgani yopiq."""
    message = "Bu bo'lim uchun ruxsatingiz yo'q."

    def has_permission(self, request, view):
        profile = _profile(request.user)
        if profile is None:
            return False
        if profile.is_superadmin:
            return True
        from .panel_scopes import may_call
        return may_call(profile, request.path, request.method)


def _panel_mfa_required():
    import sys
    from django.conf import settings
    is_test_run = len(sys.argv) > 1 and sys.argv[1] == 'test'
    return bool(getattr(settings, 'ADMIN_MFA_REQUIRED', not is_test_run))


class IsSuperAdmin(IsSuperAdminNoMFA):
    """Superadmin + server tomonda tasdiqlangan panel MFA (12 soat).

    Panel MFA ilgari faqat Next.js'da (PanelShell) tekshirilardi: o'g'irlangan JWT bilan
    API'ga to'g'ridan-to'g'ri murojaat qilib istalgan admin amalini bajarish mumkin edi.
    AdminMFAMiddleware (`/admin/`) bilan bir xil qoida: testlarda va
    ADMIN_MFA_REQUIRED=False bo'lsa talab qilinmaydi."""

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if not _panel_mfa_required():
            return True
        from .admin_mfa import is_panel_mfa_verified
        if is_panel_mfa_verified(request.user):
            return True
        from rest_framework.exceptions import PermissionDenied
        raise PermissionDenied({'detail': "Bu amal uchun panel MFA tasdig'i kerak.", 'code': 'MFA_REQUIRED'})


class IsChannelSubscribed(BasePermission):
    """Majburiy Telegram kanal obunasi — FAQAT Telegram ichidan kelgan so'rovlar uchun.

    Qoida: obuna talabi bot orqali kirgan foydalanuvchiga tegishli. Oddiy brauzerdan
    saytga kirgan odam hech qachon bloklanmaydi — hatto uning hisobiga Telegram
    ulangan bo'lsa ham. Sabab: sayt mustaqil mahsulot, unga kirish uchun Telegram
    kanaliga a'zo bo'lishni talab qilish o'rinsiz.

    Mini App esa Telegramning o'zida ochiladi, ya'ni u yerdagi foydalanuvchi — bot
    foydalanuvchisi, shuning uchun u yerda talab kuchda qoladi.

    So'rov Mini App'dan kelganini frontend `X-Telegram-Miniapp` sarlavhasi bilan
    aytadi (frontend/src/lib/api-client.ts). Bu sarlavhani qo'lda o'chirib yuborish
    mumkin — lekin uni o'chirgan odam aynan "brauzerdan kirgan foydalanuvchi"ga
    aylanadi, unga esa talab baribir qo'llanmaydi. Ya'ni bu yerda yashiringan
    imkoniyat yo'q: haqiqiy, chetlab o'tib bo'lmaydigan qatlam — botning o'zi
    (telegrambot/handlers.py), u Telegram tomonda ishlaydi."""
    message = "Davom etish uchun rasmiy Telegram kanalimizga obuna bo'ling."

    def has_permission(self, request, view):
        from telegrambot.subscription import is_subscribed

        if not request.META.get('HTTP_X_TELEGRAM_MINIAPP'):
            return True
        profile = _profile(request.user)
        if profile is None:
            return True
        return is_subscribed(profile.telegram_id)


# Eski nom (pul endpointlari shu nom bilan import qiladi) — endi IsSuperAdmin bilan bir xil.
IsSuperAdminWithMFA = IsSuperAdmin
