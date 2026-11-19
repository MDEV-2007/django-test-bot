from django.apps import AppConfig


class EduExportConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'eduexport'
    verbose_name = "EduIntelligence eksporti (faqat o'qish)"

    def ready(self):
        from django.db.models.signals import post_migrate

        from . import signals  # noqa: F401
        from .triggers import ensure_sqlite_triggers

        post_migrate.connect(
            ensure_sqlite_triggers, sender=self, dispatch_uid='eduexport_sqlite_triggers'
        )
