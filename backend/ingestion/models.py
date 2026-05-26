from django.db import models
from tenants.models import Tenant
import uuid


class DataSource(models.Model):
    """
    Represents a configured data pipeline for one client + source type.
    e.g. "Acme Corp's SAP fuel export" or "Acme Corp's PG&E utility data"
    """
    SOURCE_TYPES = [
        ('SAP', 'SAP Fuel/Procurement'),
        ('UTILITY', 'Utility Electricity'),
        ('TRAVEL', 'Corporate Travel (Concur)'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='data_sources')
    source_type = models.CharField(max_length=20, choices=SOURCE_TYPES)
    name = models.CharField(max_length=255)  # e.g. "Plant Berlin SAP Export"
    config = models.JSONField(default=dict, blank=True)  # e.g. plant_code, utility_name
    last_ingested = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.tenant.name} — {self.source_type} — {self.name}"

    class Meta:
        ordering = ['-created_at']


class IngestionRun(models.Model):
    """
    One upload event. Tracks what file came in, when, how many rows succeeded/failed.
    Immutable after completion — we never edit a run, we create a new one.
    """
    STATUS_CHOICES = [
        ('RUNNING', 'Running'),
        ('COMPLETED', 'Completed'),
        ('FAILED', 'Failed'),
        ('PARTIAL', 'Partial (some rows failed)'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    data_source = models.ForeignKey(DataSource, on_delete=models.CASCADE, related_name='runs')
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='RUNNING')
    original_filename = models.CharField(max_length=500, blank=True)
    row_count = models.IntegerField(default=0)
    error_count = models.IntegerField(default=0)
    error_log = models.JSONField(default=list, blank=True)  # list of {row, error} dicts

    def __str__(self):
        return f"{self.data_source} — {self.started_at:%Y-%m-%d %H:%M} — {self.status}"

    class Meta:
        ordering = ['-started_at']
