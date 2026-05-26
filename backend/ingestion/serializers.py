from rest_framework import serializers
from .models import DataSource, IngestionRun


class DataSourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = DataSource
        fields = ['id', 'name', 'source_type', 'config', 'last_ingested', 'created_at']
        read_only_fields = ['id', 'last_ingested', 'created_at']


class IngestionRunSerializer(serializers.ModelSerializer):
    source_type = serializers.CharField(source='data_source.source_type', read_only=True)
    source_name = serializers.CharField(source='data_source.name', read_only=True)

    class Meta:
        model = IngestionRun
        fields = [
            'id', 'source_type', 'source_name', 'started_at', 'finished_at',
            'status', 'original_filename', 'row_count', 'error_count', 'error_log'
        ]
