"""Which panel API a non-superadmin staff member may call.

A superadmin may call everything. A staff member has a list of module scopes on
`Profile.panel_scopes` and may call only the paths matched below for those scopes, with the
listed methods. Anything not listed stays superadmin-only: moving money (payment, deposit,
refund, settlement and commission approval), impersonation, password resets, roles and
scopes, user edits and exports, backups, feature flags, settings, broadcasts, the Telegram
bot and channel posts, and the audit log.

Default deny: a new endpoint is superadmin-only until a rule here names it."""
import re

SCOPES = {
    'users': 'Foydalanuvchilar',
    'content': 'Kontent',
    'exams': 'Imtihonlar',
    'learning': "Ta'lim analitikasi",
    'finance': 'Moliya',
    'ads': 'Reklama',
    'growth': "O'sish analitikasi",
}

ANY = '*'  # any staff member with at least one scope
READ = frozenset({'GET', 'HEAD', 'OPTIONS'})
ALL = None

_RULES = [
    # MFA, Inbox and search are part of the shell; Inbox and search filter by scope themselves.
    (r'/api/panel/mfa/', ANY, ALL),
    (r'/api/panel/(inbox|search)/$', ANY, READ),

    (r'/api/panel/users/$', 'users', READ),
    (r'/api/panel/users/\d+/$', 'users', READ),
    (r'/api/panel/users/\d+/toggle-block/$', 'users', ALL),
    (r'/api/panel/teachers/$', 'users', READ),
    (r'/api/panel/teachers/\d+/verify/$', 'users', ALL),

    (r'/api/panel/(subjects|testsets|lessons|games|reels|question-reports'
     r'|explanation-drafts|topic-suggestions)(/|$)', 'content', ALL),

    (r'/api/panel/mocks/$', 'exams', READ),
    (r'/api/panel/mocks/live/$', 'exams', READ),
    (r'/api/panel/mocks/(attempts|registrations)/\d+/review/$', 'exams', ALL),
    (r'/api/panel/mocks/\d+/remind/$', 'exams', ALL),
    (r'/api/panel/attempts/$', 'exams', READ),
    (r'/api/panel/attempts/\d+/$', 'exams', READ),
    (r'/api/panel/stress-exam/?$', 'exams', ALL),
    (r'/api/panel/system/anti-cheat/$', 'exams', READ),
    (r'/api/mock-events/', 'exams', READ),

    (r'/api/panel/$', 'learning', READ),
    (r'/api/panel/intelligence/', 'learning', ALL),

    (r'/api/panel/finance/$', 'finance', READ),
    (r'/api/panel/payments/$', 'finance', READ),
    (r'/api/panel/payments/\d+/$', 'finance', READ),
    (r'/api/panel/promocodes/', 'finance', ALL),
    (r'/api/panel/shop/', 'finance', ALL),
    (r'/api/premium/admin/plans/', 'finance', READ),
    (r'/api/v1/partners/admin/(programs|commissions)/$', 'finance', READ),

    (r'/api/panel/advertisers/', 'ads', ALL),
    (r'/api/panel/campaigns/?', 'ads', ALL),
    (r'/api/v1/ads-admin/(deposits|pricing|fraud)/$', 'ads', READ),
    (r'/api/v1/ads-admin/disputes/', 'ads', ALL),

    (r'/api/panel/overview/$', 'growth', READ),
    (r'/api/panel/marketing/analytics/$', 'growth', READ),
    (r'/api/analytics/(growth|business)/$', 'growth', READ),
    (r'/api/panel/surveys/', 'growth', ALL),
    (r'/api/panel/(community|stories)(/|$)', 'growth', ALL),
]
RULES = [(re.compile('^' + pattern), scope, methods) for pattern, scope, methods in _RULES]


def scopes_of(profile):
    """'*' for a superadmin, else the set of valid scopes on the profile."""
    if profile is None:
        return set()
    if profile.is_superadmin:
        return ANY
    return {s for s in (profile.panel_scopes or []) if s in SCOPES}


def has_scope(profile, scope):
    granted = scopes_of(profile)
    return granted == ANY or scope in granted


def may_call(profile, path, method):
    granted = scopes_of(profile)
    if granted == ANY:
        return True
    if not granted:
        return False
    for pattern, scope, methods in RULES:
        if pattern.match(path) and (methods is None or method in methods):
            if scope == ANY or scope in granted:
                return True
    return False
