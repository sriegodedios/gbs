from django.contrib import admin

from .models import OutboxEvent


@admin.register(OutboxEvent)
class OutboxEventAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "event_type",
        "occurred_at",
        "dispatched_at",
    )

    list_filter = ("event_type", "dispatched_at")

    search_fields = ("id", "event_type")

    readonly_fields = (
        "id",
        "event_type",
        "payload",
        "occurred_at",
        "dispatched_at",
        "created_at",
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False