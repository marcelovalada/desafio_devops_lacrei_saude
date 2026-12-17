from django.contrib import admin

from punch_clock.models import PunchClock


@admin.register(PunchClock)
class PunchClockAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "type", "timestamp", "created_at")
    list_filter = ("type",)
    search_fields = ("user__name", "user__email")
    ordering = ("-timestamp",)
