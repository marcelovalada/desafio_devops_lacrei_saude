from django.contrib import admin

from work_settings.models import Settings


@admin.register(Settings)
class SettingsAdmin(admin.ModelAdmin):
    list_display = ("id", "workday_hours", "overtime_rate", "updated_at")
