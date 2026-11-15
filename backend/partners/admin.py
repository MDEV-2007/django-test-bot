from django.contrib import admin

from .models import PartnerAttribution, PartnerCommission, PartnerProgram


@admin.register(PartnerProgram)
class PartnerProgramAdmin(admin.ModelAdmin):
    list_display = ('center', 'code', 'commission_percent', 'status', 'approved_at')
    list_filter = ('status',)
    # Tasdiq va foiz API servisi orqali (audit bilan).
    readonly_fields = ('code', 'commission_percent', 'status', 'approved_by', 'approved_at')


class _ReadOnly(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PartnerAttribution)
class PartnerAttributionAdmin(_ReadOnly):
    list_display = ('program', 'created_at')


@admin.register(PartnerCommission)
class PartnerCommissionAdmin(_ReadOnly):
    list_display = ('program', 'payment', 'base_amount', 'percent', 'amount', 'status', 'created_at')
    list_filter = ('status',)
