from rest_framework import serializers
from .models import ActivityRow, AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = AuditLog
        fields = ['id', 'action', 'username', 'timestamp', 'before_state', 'after_state', 'note']


class ActivityRowSerializer(serializers.ModelSerializer):
    audit_logs = AuditLogSerializer(many=True, read_only=True)
    approved_by_name = serializers.CharField(source='approved_by.username', read_only=True)
    scope_display = serializers.CharField(source='get_scope_display', read_only=True)
    category_display = serializers.CharField(source='get_category_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = ActivityRow
        fields = [
            'id', 'source_type', 'scope', 'scope_display', 'category', 'category_display',
            'activity_value', 'activity_unit', 'co2e_kg', 'emission_factor',
            'emission_factor_source', 'period_start', 'period_end',
            'status', 'status_display', 'flagged_reason', 'analyst_note',
            'approved_by_name', 'approved_at', 'is_edited', 'original_co2e_kg',
            'description', 'location', 'raw_data', 'source_row_id',
            'created_at', 'updated_at', 'audit_logs',
        ]
        read_only_fields = [
            'id', 'source_type', 'scope', 'category', 'raw_data', 'source_row_id',
            'emission_factor', 'emission_factor_source', 'created_at', 'updated_at',
            'audit_logs', 'approved_by_name', 'approved_at',
        ]


class ActivityRowListSerializer(serializers.ModelSerializer):
    """Lighter serializer for list views — no raw_data or audit logs."""
    scope_display = serializers.CharField(source='get_scope_display', read_only=True)
    category_display = serializers.CharField(source='get_category_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = ActivityRow
        fields = [
            'id', 'source_type', 'scope', 'scope_display', 'category', 'category_display',
            'activity_value', 'activity_unit', 'co2e_kg', 'period_start', 'period_end',
            'status', 'status_display', 'description', 'location', 'is_edited',
            'flagged_reason', 'created_at',
        ]
