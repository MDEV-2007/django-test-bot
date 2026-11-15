from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'accounts'

    def ready(self):
        from . import tokens  # noqa: F401 — installs Token.for_user revocation generation hook
        from . import signals  # noqa: F401 — referral bonusi birinchi tugatilgan testda

