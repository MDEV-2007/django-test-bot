from django.contrib import admin, messages

from .entitlements import refund_mock_credit
from .models import (MockCreditPeriod, MockCreditRedemption, MockCreditTransaction, Payment,
                     SubscriptionPlan)


@admin.register(SubscriptionPlan)
class SubscriptionPlanAdmin(admin.ModelAdmin):
    list_display = ('name', 'plan_type', 'price', 'duration_days', 'monthly_mock_credits', 'is_active', 'order')
    list_editable = ('is_active', 'order')


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('profile', 'plan', 'amount', 'status', 'source', 'created_at')
    list_filter = ('status', 'source')


class _ReadOnlyAdmin(admin.ModelAdmin):
    """Kredit balansi faqat entitlements.py orqali o'zgaradi — admin qo'lda tahrir qilmaydi."""
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(MockCreditPeriod)
class MockCreditPeriodAdmin(_ReadOnlyAdmin):
    list_display = ('profile', 'payment', 'starts_at', 'ends_at', 'credits_used', 'credits_total')
    search_fields = ('profile__user__username',)


@admin.register(MockCreditRedemption)
class MockCreditRedemptionAdmin(_ReadOnlyAdmin):
    list_display = ('profile', 'test', 'status', 'created_at')
    list_filter = ('status',)
    search_fields = ('profile__user__username', 'test__title')
    actions = ['refund_selected']

    def has_change_permission(self, request, obj=None):
        # Actionlar change ruxsatini talab qiladi; faqat superuser kredit qaytaradi.
        return request.user.is_superuser

    def get_readonly_fields(self, request, obj=None):
        return [f.name for f in self.model._meta.fields]

    @admin.action(description="Kreditni qaytarish (texnik xato / bekor qilingan tadbir)")
    def refund_selected(self, request, queryset):
        done = sum(refund_mock_credit(r, request.user, note="Admin action") for r in queryset)
        self.message_user(request, f"{done} ta kredit qaytarildi.", messages.SUCCESS)


@admin.register(MockCreditTransaction)
class MockCreditTransactionAdmin(_ReadOnlyAdmin):
    list_display = ('profile', 'kind', 'amount', 'period', 'actor', 'note', 'created_at')
    list_filter = ('kind',)
    search_fields = ('profile__user__username',)
