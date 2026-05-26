from django.db import models
from django.contrib.auth.models import User
from tenants.models import Tenant
from ingestion.models import IngestionRun
import uuid


class ActivityRow(models.Model):
    """
    The normalized, canonical record of one emission-producing activity.

    This is the heart of the data model. Every row represents one activity
    (e.g. 500L of diesel at Plant Berlin, or 1200 kWh at facility X in March,
    or one business flight LHR→JFK).

    Design decisions:
    - raw_data (JSONField): preserves the original source row verbatim.
      If our normalization logic has a bug, we can reprocess without re-uploading.
    - source_row_id: the original identifier from the source file (idempotency key).
      Re-uploading the same file won't create duplicate rows.
    - period_start/period_end: billing periods don't align to calendar months.
      A utility bill might run Feb 15 to Mar 14. Storing both dates lets us
      prorate correctly across reporting periods.
    - co2e_kg: computed at ingest time from activity_value × emission_factor.
      original_co2e_kg stores what we first computed, before any analyst correction.
    """

    SCOPE_CHOICES = [
        (1, 'Scope 1 — Direct Emissions'),
        (2, 'Scope 2 — Purchased Electricity'),
        (3, 'Scope 3 — Value Chain'),
    ]

    CATEGORY_CHOICES = [
        ('fuel_combustion', 'Fuel Combustion (Scope 1)'),
        ('purchased_electricity', 'Purchased Electricity (Scope 2)'),
        ('business_travel_air', 'Business Travel — Air (Scope 3)'),
        ('business_travel_hotel', 'Business Travel — Hotel (Scope 3)'),
        ('business_travel_car', 'Business Travel — Car/Ground (Scope 3)'),
    ]

    STATUS_CHOICES = [
        ('PENDING', 'Pending Review'),
        ('FLAGGED', 'Flagged for Review'),
        ('APPROVED', 'Approved'),
        ('LOCKED', 'Locked for Audit'),
    ]

    SOURCE_TYPES = [
        ('SAP', 'SAP'),
        ('UTILITY', 'Utility'),
        ('TRAVEL', 'Travel'),
    ]

    UNIT_CHOICES = [
        ('L', 'Litres'),
        ('m3', 'Cubic Metres'),
        ('kg', 'Kilograms'),
        ('kWh', 'Kilowatt-hours'),
        ('km', 'Kilometres'),
        ('miles', 'Miles'),
    ]

    EMISSION_FACTOR_SOURCES = [
        ('DEFRA_2023', 'DEFRA 2023'),
        ('DEFRA_2024', 'DEFRA 2024'),
        ('GHG_PROTOCOL', 'GHG Protocol'),
        ('IEA_2023', 'IEA 2023 Grid Factors'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    # Tenant isolation — every query must filter by this
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='activity_rows')

    # Provenance — which upload produced this row
    ingestion_run = models.ForeignKey(
        IngestionRun, on_delete=models.SET_NULL,
        null=True, related_name='activity_rows'
    )
    source_type = models.CharField(max_length=20, choices=SOURCE_TYPES)

    # GHG categorization
    scope = models.IntegerField(choices=SCOPE_CHOICES)
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES)

    # The activity measurement (what the source reported)
    activity_value = models.DecimalField(max_digits=14, decimal_places=4)
    activity_unit = models.CharField(max_length=20, choices=UNIT_CHOICES)

    # The computed emission (activity × factor)
    co2e_kg = models.DecimalField(max_digits=14, decimal_places=4)
    emission_factor = models.DecimalField(max_digits=10, decimal_places=6)
    emission_factor_source = models.CharField(max_length=30, choices=EMISSION_FACTOR_SOURCES)

    # Time period — NOT a single date because utility billing ≠ calendar months
    period_start = models.DateField()
    period_end = models.DateField()

    # Source-of-truth: the original row exactly as it came in
    raw_data = models.JSONField()

    # Idempotency: prevents duplicate rows on re-upload
    source_row_id = models.CharField(max_length=500)

    # Analyst workflow state machine
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    flagged_reason = models.TextField(blank=True)
    analyst_note = models.TextField(blank=True)
    approved_by = models.ForeignKey(
        User, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='approved_rows'
    )
    approved_at = models.DateTimeField(null=True, blank=True)

    # Edit tracking
    is_edited = models.BooleanField(default=False)
    original_co2e_kg = models.DecimalField(
        max_digits=14, decimal_places=4,
        null=True, blank=True,
        help_text="Populated when analyst corrects the computed value"
    )

    # Descriptive metadata (varies by source)
    description = models.CharField(max_length=500, blank=True)  # e.g. "LHR → JFK Economy"
    location = models.CharField(max_length=255, blank=True)     # e.g. plant code, facility name

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.tenant.name} | {self.category} | {self.period_start} | {self.co2e_kg}kg CO2e"

    class Meta:
        ordering = ['-period_start']
        # Idempotency constraint: same source row can't be imported twice
        unique_together = [['tenant', 'source_type', 'source_row_id']]
        indexes = [
            models.Index(fields=['tenant', 'status']),
            models.Index(fields=['tenant', 'scope']),
            models.Index(fields=['tenant', 'period_start', 'period_end']),
        ]


class AuditLog(models.Model):
    """
    Immutable append-only log of every analyst action.
    We never update or delete audit log entries.
    Required for SOC2 / audit trail compliance.
    """
    ACTION_CHOICES = [
        ('APPROVED', 'Approved'),
        ('FLAGGED', 'Flagged'),
        ('EDITED', 'Edited'),
        ('LOCKED', 'Locked'),
        ('NOTE_ADDED', 'Note Added'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    activity_row = models.ForeignKey(
        ActivityRow, on_delete=models.CASCADE, related_name='audit_logs'
    )
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    timestamp = models.DateTimeField(auto_now_add=True)
    before_state = models.JSONField(null=True, blank=True)
    after_state = models.JSONField(null=True, blank=True)
    note = models.TextField(blank=True)

    def __str__(self):
        return f"{self.action} on {self.activity_row_id} by {self.user} at {self.timestamp}"

    class Meta:
        ordering = ['-timestamp']
