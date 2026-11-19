from django.apps import AppConfig


class EduExportConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'eduexport'
    verbose_name = "EduIntelligence eksporti (faqat o'qish)"

    def ready(self):
        from . import signals  # noqa: F401
