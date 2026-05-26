from django.contrib import admin
from .models import ActivityRow, AuditLog

@admin.register(ActivityRow)
class ActivityRowAdmin(admin.ModelAdmin):
    list_display = ['description', 'tenant', 'source_type', 'scope', 'co2e_kg', 'status', 'period_start']
    list_filter = ['status', 'scope', 'source_type', 'tenant']
    readonly_fields = ['raw_data', 'source_row_id', 'created_at', 'updated_at']
    search_fields = ['description', 'location', 'source_row_id']

@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ['action', 'activity_row', 'user', 'timestamp']
    readonly_fields = ['activity_row', 'user', 'action', 'timestamp', 'before_state', 'after_state']
