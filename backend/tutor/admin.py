from django.contrib import admin

from .models import LearningPlan, LearningPlanTask


class TaskInline(admin.TabularInline):
    model = LearningPlanTask
    extra = 0
    fields = ('scheduled_date', 'task_type', 'title', 'duration_minutes', 'priority', 'status')
    readonly_fields = fields


@admin.register(LearningPlan)
class LearningPlanAdmin(admin.ModelAdmin):
    # Plans only; chat messages and memory are deliberately not exposed in admin.
    list_display = ('id', 'plan_type', 'status', 'period_start', 'period_end', 'generated_by', 'created_at')
    list_filter = ('plan_type', 'status', 'generated_by')
    readonly_fields = ('profile', 'replaces')
    inlines = [TaskInline]
