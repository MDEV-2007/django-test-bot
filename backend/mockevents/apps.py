from django.apps import AppConfig


class MockEventsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'mockevents'
    verbose_name = 'Mock tadbirlar va tashkilotchilar'

    def ready(self):
        from . import signals  # noqa: F401
