from django.contrib import admin
from .models import DataSource, IngestionRun

@admin.register(DataSource)
class DataSourceAdmin(admin.ModelAdmin):
    list_display = ['name', 'tenant', 'source_type', 'last_ingested', 'created_at']
    list_filter = ['source_type', 'tenant']

@admin.register(IngestionRun)
class IngestionRunAdmin(admin.ModelAdmin):
    list_display = ['data_source', 'started_at', 'status', 'row_count', 'error_count']
    list_filter = ['status']
    readonly_fields = ['error_log']
