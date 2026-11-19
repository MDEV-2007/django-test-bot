from tests_app.versioning import refresh_question_version
import csv

from django.contrib import admin, messages
from django.db import models
from django.http import HttpResponse
from adminsortable2.admin import SortableTabularInline, SortableAdminBase
from .importing import ActiveMockError, archive_testset
from .models import (
    Subject, Question, AnswerOption, MatchingPair, SubQuestion,
    QuestionGroup, GroupOption, TestSet, Attempt, AttemptAnswer, AIFeedback,
    ExamSection, AcceptedAnswer, ExamSurvey,
)



@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug')
    prepopulated_fields = {'slug': ('name',)}


class AnswerOptionInline(admin.TabularInline):
    # Plain (not sortable2) — AnswerOption has no `order` column, it's ordered by id.
    # Reordering A/B/C/D after creation isn't a real workflow need here; adding a
    # dedicated order field just for drag-drop would be schema churn for no real gain.
    model = AnswerOption
    extra = 4
    verbose_name = "Variant"
    verbose_name_plural = "Variantli savol uchun variantlar (single_choice / image_based / table_based)"


class MatchingPairInline(SortableTabularInline):
    model = MatchingPair
    extra = 4
    verbose_name = "Juftlik"
    verbose_name_plural = "Moslashtirish qatorlari (chap ustunni bo'sh qoldirsangiz — chalg'ituvchi bo'ladi)"


class SubQuestionInline(SortableTabularInline):
    model = SubQuestion
    extra = 2
    verbose_name = "Qism-savol"
    verbose_name_plural = "Ochiq savol qism-savollari (a, b... — bo'sh qoldirsangiz, savol bo'linmagan hisoblanadi)"


class AcceptedAnswerInline(SortableTabularInline):
    """Bo'shliqli (gap_fill) va TRUE/FALSE/NOT GIVEN savollarning to'g'ri javoblari.
    Bir nechta qator = bir nechta maqbul variant (masalan "forest" va "the forest")."""
    model = AcceptedAnswer
    extra = 2
    verbose_name = "Qabul qilinadigan javob"
    verbose_name_plural = "Qabul qilinadigan javoblar"


@admin.register(Question)
class QuestionAdmin(SortableAdminBase, admin.ModelAdmin):
    def save_model(self, request, obj, form, change):
        if change:  # the admin change view runs in a transaction; serialize edits (G4)
            Question.objects.select_for_update().filter(pk=obj.pk).values_list('pk', flat=True).first()
        super().save_model(request, obj, form, change)

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        refresh_question_version(form.instance)  # options are saved as inlines (G4)

    list_display = ('short_body', 'question_type', 'topic', 'difficulty', 'category', 'points')
    search_fields = ('body', 'topic__title')
    list_filter = ('question_type', 'difficulty', 'category', 'topic')
    fieldsets = (
        (None, {
            'fields': ('topic', 'body', 'question_type', 'difficulty', 'category', 'points', 'explanation'),
        }),
        ("Rasm (image_based / xarita / diagramma)", {
            'fields': ('image', 'image_url', 'image_position', 'audio_url'),
            'classes': ('collapse',),
        }),
        ("Ochiq javobli savol — bo'linmagan holat (AI baholaydi)", {
            'fields': ('reference_answer',),
            'classes': ('collapse',),
            'description': "Agar bu savolda pastdagi 'Qism-savol' bo'limida hech narsa bo'lmasa, "
                            "shu yerdagi namunaviy javob ishlatiladi.",
        }),
        ("Guruhlangan savol (grouped_item)", {
            'fields': ('group', 'correct_group_option'),
            'classes': ('collapse',),
        }),
        ("CEFR imtihoni", {
            'fields': ('section', 'exam_number', 'max_words', 'tfng_style', 'min_words'),
            'classes': ('collapse',),
            'description': "Savol qaysi partga tegishli va varaqadagi rasmiy raqami. "
                            "Bo'shliqli savol uchun to'g'ri javoblar pastdagi "
                            "'Qabul qilinadigan javob' bo'limida yoziladi.",
        }),
    )

    def short_body(self, obj):
        from django.utils.html import strip_tags
        return strip_tags(obj.body)[:70]
    short_body.short_description = "Savol"

    def get_inline_instances(self, request, obj=None):
        """Only show the inline that actually matches this question's type — a matching
        question doesn't need answer-option rows, an open_written question doesn't need
        matching pairs, etc. For a brand-new (unsaved) question, show every inline since
        the type may still change before the first save."""
        if obj is None:
            inline_classes = [AnswerOptionInline, MatchingPairInline, SubQuestionInline,
                              AcceptedAnswerInline]
        elif obj.question_type == 'matching':
            inline_classes = [MatchingPairInline]
        elif obj.question_type == 'open_written':
            inline_classes = [SubQuestionInline]
        elif obj.question_type == 'grouped_item':
            inline_classes = []
        elif obj.question_type in ('gap_fill', 'tfng'):
            inline_classes = [AcceptedAnswerInline]
        elif obj.question_type == 'writing_task':
            inline_classes = []
        else:  # single_choice / image_based / table_based
            inline_classes = [AnswerOptionInline]
        return [cls(self.model, self.admin_site) for cls in inline_classes]


class GroupOptionInline(SortableTabularInline):
    model = GroupOption
    extra = 6
    verbose_name = "Bank varianti"
    verbose_name_plural = "Umumiy javob banki variantlari (A, B, C...)"


@admin.register(QuestionGroup)
class QuestionGroupAdmin(SortableAdminBase, admin.ModelAdmin):
    list_display = ('test_set', 'instruction', 'order')
    list_filter = ('test_set',)
    inlines = [GroupOptionInline]


@admin.register(Attempt)
class AttemptAdmin(admin.ModelAdmin):
    list_display = ('profile', 'test', 'score', 'correct_answers', 'wrong_answers', 'skipped_answers', 'is_completed')
    list_filter = ('is_completed', 'test')
    search_fields = ('profile__user__username', 'test__title')


class MockAttemptResult(Attempt):
    class Meta:
        proxy = True
        app_label = 'tests_app'
        verbose_name = "Mock natijasi"
        verbose_name_plural = "Mock natijalari (Jonli Mock)"


@admin.register(MockAttemptResult)
class MockAttemptResultAdmin(admin.ModelAdmin):
    list_display = (
        'profile', 'test', 'score_display', 'grade_display',
        'correct_answers', 'wrong_answers', 'time_spent_display',
        'completed_at', 'is_completed'
    )
    list_filter = ('test', 'is_completed', 'completed_at')
    search_fields = (
        'profile__user__username', 'profile__user__first_name',
        'profile__user__last_name', 'test__title'
    )
    ordering = ('-score', '-completed_at')
    readonly_fields = (
        'profile', 'test', 'score', 'correct_answers',
        'wrong_answers', 'skipped_answers', 'started_at',
        'completed_at', 'is_completed'
    )
    actions = ['export_csv']

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.filter(
            models.Q(test__is_live_mock=True) |
            models.Q(mock_attempt__isnull=False) |
            models.Q(test__title__icontains='mock')
        ).distinct()

    @admin.display(description='Ball', ordering='score')
    def score_display(self, obj):
        if obj.score is None:
            return "—"
        return f"{obj.score:.1f}%"

    @admin.display(description='Daraja')
    def grade_display(self, obj):
        s = obj.score or 0
        c = obj.correct_answers or 0
        if s >= 80 or c >= 34:
            return "A+ (Oltin)"
        if s >= 65 or c >= 28:
            return "A (A'lo)"
        if s >= 55 or c >= 24:
            return "B+ (Yaxshi)"
        if s >= 48 or c >= 21:
            return "B (Qoniqarli)"
        if s >= 40 or c >= 18:
            return "C+ (O'tish)"
        return "— (Sertifikatsiz)"

    @admin.action(description="Belgilangan natijalarni CSV qilib yuklash")
    def export_csv(self, request, queryset):
        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="mock_natijalari_admin.csv"'
        response.write('\ufeff')
        writer = csv.writer(response)
        writer.writerow(["F.I.SH", "Username", "Test", "Ball", "To'g'ri", "Xato", "Topshirilgan sana"])
        for obj in queryset.order_by('-score'):
            u = obj.profile.user
            name = f"{u.first_name} {u.last_name}".strip() or u.username
            writer.writerow([
                name, u.username, obj.test.title if obj.test else "Mock",
                f"{obj.score:.1f}" if obj.score is not None else '',
                obj.correct_answers, obj.wrong_answers,
                obj.completed_at.strftime('%Y-%m-%d %H:%M') if obj.completed_at else 'Davom etmoqda'
            ])
        return response


class ExamSectionInline(admin.TabularInline):
    model = ExamSection
    extra = 0
    fields = ('skill', 'part_number', 'title', 'audio', 'audio_url', 'order')
    show_change_link = True


@admin.register(TestSet)
class TestSetAdmin(admin.ModelAdmin):
    list_display = ('title', 'subject', 'category', 'duration_minutes', 'is_live_mock', 'is_published', 'is_premium', 'price', 'created_at')
    list_filter = ('category', 'subject', 'is_live_mock', 'is_published', 'is_premium')
    search_fields = ('title', 'description')
    filter_horizontal = ('questions', 'remind_users')
    inlines = [ExamSectionInline]
    fieldsets = (
        (None, {
            'fields': ('title', 'description', 'subject', 'category', 'duration_minutes', 'created_by')
        }),
        ("Jonli Mock va Sozlamalar", {
            'fields': ('is_live_mock', 'scheduled_at', 'is_published', 'is_premium', 'price', 'notify_all')
        }),
        ("CEFR Audio (Super Admin)", {
            'fields': ('listening_audio',),
            'description': "Butun Listening bo'limi uchun umumiy audio trek (MP3/WAV). Agar yuklansa, barcha Listening partlarida shu audio avtomatik ishlaydi."
        }),
        ("Savollar", {
            'fields': ('questions', 'question_order')
        }),
    )

    # Deleting a TestSet cascades to its attempts and answers. A test students already
    # took is archived instead (like the teacher API and the importers do).
    def delete_model(self, request, obj):
        if obj.has_attempts:
            try:
                archive_testset(obj)
            except ActiveMockError as exc:
                self.message_user(request, str(exc), level=messages.ERROR)
                return
            self.message_user(
                request,
                f"'{obj.title}' testida urinishlar bor — o'chirilmadi, arxivlandi.",
                level=messages.WARNING,
            )
            return
        super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        taken = list(queryset.filter(attempts__isnull=False).distinct())
        for test in list(taken):
            try:
                archive_testset(test)
            except ActiveMockError as exc:
                self.message_user(request, str(exc), level=messages.ERROR)
        if taken:
            self.message_user(
                request,
                f"{len(taken)} ta testda urinishlar bor — o'chirilmadi, arxivlandi.",
                level=messages.WARNING,
            )
        super().delete_queryset(request, queryset.exclude(pk__in=[t.pk for t in taken]))


@admin.register(AttemptAnswer)
class AttemptAnswerAdmin(admin.ModelAdmin):
    list_display = ('attempt', 'question', 'selected_choice', 'grouped_option', 'is_correct')
    list_filter = ('is_correct',)


@admin.register(AIFeedback)
class AIFeedbackAdmin(admin.ModelAdmin):
    list_display = ('attempt', 'predicted_score', 'created_at')


class ExamSectionQuestionInline(admin.TabularInline):
    """Partga tegishli savollar — faqat ko'rish uchun ro'yxat; savolning o'zi
    Question sahifasida tahrirlanadi."""
    model = Question
    fk_name = 'section'
    extra = 0
    fields = ('exam_number', 'question_type', 'body')
    readonly_fields = ('body',)
    ordering = ('exam_number',)
    show_change_link = True


@admin.register(ExamSection)
class ExamSectionAdmin(admin.ModelAdmin):
    list_display = ('test_set', 'skill', 'part_number', 'title', 'question_count')
    list_filter = ('skill', 'test_set')
    search_fields = ('title', 'instruction', 'test_set__title')
    inlines = [ExamSectionQuestionInline]
    fieldsets = (
        (None, {'fields': ('test_set', 'skill', 'part_number', 'order', 'title', 'instruction',
                            'duration_minutes')}),
        ("O'qish matni", {
            'fields': ('passage',),
            'description': "Matn ichidagi bo'shliqni {{9}} ko'rinishida yozing — 9 savolning "
                            "imtihon raqami. O'quvchi shu joyda kichik kiritish maydonini ko'radi.",
        }),
        ("Audio (Listening)", {'fields': ('audio', 'audio_url', 'audio_play_limit')}),
        ("Rasm (xarita — Listening Part 4)", {'fields': ('image',)}),
    )

    def question_count(self, obj):
        return obj.questions.count()
    question_count.short_description = "Savollar"


@admin.register(ExamSurvey)
class ExamSurveyAdmin(admin.ModelAdmin):
    list_display = ('user', 'test', 'difficulty', 'platform_rating', 'created_at')
    list_filter = ('difficulty', 'platform_rating', 'test', 'created_at')
    search_fields = ('user__username', 'user__first_name', 'user__last_name', 'comment', 'test__title')
    readonly_fields = ('created_at',)

