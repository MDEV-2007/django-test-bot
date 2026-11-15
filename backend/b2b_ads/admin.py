from django.contrib import admin
from .models import EduCenterCampaign, StudentLeadSubmission


@admin.register(EduCenterCampaign)
class EduCenterCampaignAdmin(admin.ModelAdmin):
    list_display = ('center_name', 'target_subject', 'target_region', 'max_score_threshold', 'is_active', 'created_at')
    list_filter = ('is_active', 'target_subject', 'target_region')
    search_fields = ('center_name', 'title', 'description')
    ordering = ('-created_at',)


@admin.register(StudentLeadSubmission)
class StudentLeadSubmissionAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'phone_number', 'telegram_username', 'campaign', 'predicted_dtm_score', 'created_at')
    list_filter = ('campaign', 'created_at')
    search_fields = ('full_name', 'phone_number', 'telegram_username', 'weakest_topics')
    readonly_fields = ('created_at',)
    ordering = ('-created_at',)


from .models import AdDeposit, AdPricing, AdWallet, AdWalletTransaction  # noqa: E402


@admin.register(AdPricing)
class AdPricingAdmin(admin.ModelAdmin):
    """Versiyalangan narx: yangi narx = yangi qator. Mavjud qatorni faqat o'chirib
    (is_active=False) qo'yish mumkin — snapshot qilingan kampaniyalar o'zgarmaydi."""
    list_display = ('billing_model', 'price', 'min_campaign_budget', 'region', 'valid_from', 'is_active', 'note')
    list_filter = ('billing_model', 'is_active')

    def get_readonly_fields(self, request, obj=None):
        if obj is None:
            return ('created_by',)
        return [f.name for f in self.model._meta.fields if f.name != 'is_active']

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)

    def has_delete_permission(self, request, obj=None):
        return False


class _ReadOnly(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AdWallet)
class AdWalletAdmin(_ReadOnly):
    list_display = ('center', 'balance', 'updated_at')


@admin.register(AdWalletTransaction)
class AdWalletTransactionAdmin(_ReadOnly):
    list_display = ('wallet', 'campaign', 'kind', 'billable_event', 'amount', 'balance_after', 'refunded', 'created_at')
    list_filter = ('kind', 'billable_event', 'refunded')


@admin.register(AdDeposit)
class AdDepositAdmin(_ReadOnly):
    list_display = ('center', 'amount', 'status', 'created_at', 'reviewed_by')
    list_filter = ('status',)
