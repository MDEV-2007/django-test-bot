from django.contrib import admin

from .models import (EventExpense, EventLedgerEntry, EventRefund, MockEvent, MockOrganizer,
                     OrganizerSettlement)


@admin.register(MockOrganizer)
class MockOrganizerAdmin(admin.ModelAdmin):
    list_display = ('name', 'owner', 'status', 'default_share_percent', 'contract_ref')
    list_filter = ('status',)
    search_fields = ('name', 'owner__username')


@admin.register(MockEvent)
class MockEventAdmin(admin.ModelAdmin):
    list_display = ('test', 'event_type', 'organizer', 'status', 'share_percent', 'share_approved_at')
    list_filter = ('event_type', 'status')
    # Ulush tasdig'i, bekor qilish va hisob-kitob faqat API servislari orqali (audit bilan).
    readonly_fields = ('share_approved_by', 'share_approved_at', 'status', 'cancelled_at', 'cancel_reason')


class _ReadOnly(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(EventLedgerEntry)
class EventLedgerEntryAdmin(_ReadOnly):
    list_display = ('event', 'kind', 'direction', 'amount', 'actor', 'note', 'created_at')
    list_filter = ('kind', 'direction')


@admin.register(EventRefund)
class EventRefundAdmin(_ReadOnly):
    list_display = ('event', 'registration', 'amount', 'status', 'paid_at')
    list_filter = ('status',)


@admin.register(OrganizerSettlement)
class OrganizerSettlementAdmin(_ReadOnly):
    list_display = ('event', 'organizer', 'organizer_amount', 'platform_amount', 'status', 'paid_at')
    list_filter = ('status',)


@admin.register(EventExpense)
class EventExpenseAdmin(_ReadOnly):
    list_display = ('event', 'kind', 'amount', 'note', 'created_by', 'created_at')
