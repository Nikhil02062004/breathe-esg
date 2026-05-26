from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from django.utils import timezone
from django.db import IntegrityError

from .models import DataSource, IngestionRun
from .serializers import DataSourceSerializer, IngestionRunSerializer
from .parsers.sap_parser import parse_sap_file
from .parsers.utility_parser import parse_utility_file
from .parsers.travel_parser import parse_travel_file
from activity.models import ActivityRow


class DataSourceListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        tenant = request.user.tenant_profile.tenant
        sources = DataSource.objects.filter(tenant=tenant)
        return Response(DataSourceSerializer(sources, many=True).data)

    def post(self, request):
        tenant = request.user.tenant_profile.tenant
        data = request.data.copy()
        data['tenant'] = str(tenant.id)
        serializer = DataSourceSerializer(data=data)
        if serializer.is_valid():
            serializer.save(tenant=tenant)
            return Response(serializer.data, status=201)
        return Response(serializer.errors, status=400)


class UploadView(APIView):
    """
    POST /api/ingestion/upload/
    Accepts a file + source_type, runs the appropriate parser,
    creates ActivityRow records, returns ingestion summary.
    """
    permission_classes = [IsAuthenticated]

    PARSERS = {
        'SAP':     parse_sap_file,
        'UTILITY': parse_utility_file,
        'TRAVEL':  parse_travel_file,
    }

    def post(self, request):
        tenant = request.user.tenant_profile.tenant
        file_obj = request.FILES.get('file')
        source_type = request.data.get('source_type', '').upper()
        datasource_id = request.data.get('datasource_id')
        country = request.data.get('country', 'UK')  # for utility grid factors

        if not file_obj:
            return Response({'error': 'No file provided'}, status=400)
        if source_type not in self.PARSERS:
            return Response({'error': f'source_type must be one of: {list(self.PARSERS.keys())}'}, status=400)

        # Get or auto-create a DataSource
        if datasource_id:
            try:
                data_source = DataSource.objects.get(id=datasource_id, tenant=tenant)
            except DataSource.DoesNotExist:
                return Response({'error': 'DataSource not found'}, status=404)
        else:
            data_source, _ = DataSource.objects.get_or_create(
                tenant=tenant,
                source_type=source_type,
                name=f"{source_type} Upload",
            )

        # Create the ingestion run record
        run = IngestionRun.objects.create(
            data_source=data_source,
            original_filename=file_obj.name,
            status='RUNNING',
        )

        # Read and parse the file
        file_content = file_obj.read()
        parser_fn = self.PARSERS[source_type]

        try:
            if source_type == 'UTILITY':
                parsed_rows, errors = parser_fn(file_content, file_obj.name, country=country)
            else:
                parsed_rows, errors = parser_fn(file_content, file_obj.name)
        except Exception as e:
            run.status = 'FAILED'
            run.error_log = [{'error': str(e)}]
            run.finished_at = timezone.now()
            run.save()
            return Response({'error': f'Parser failed: {str(e)}'}, status=500)

        # Save ActivityRows
        created = 0
        skipped = 0
        for row_data in parsed_rows:
            try:
                ActivityRow.objects.create(
                    tenant=tenant,
                    ingestion_run=run,
                    source_type=source_type,
                    scope=row_data['scope'],
                    category=row_data['category'],
                    activity_value=row_data['activity_value'],
                    activity_unit=row_data['activity_unit'],
                    co2e_kg=row_data['co2e_kg'],
                    emission_factor=row_data['emission_factor'],
                    emission_factor_source=row_data['emission_factor_source'],
                    period_start=row_data['period_start'],
                    period_end=row_data['period_end'],
                    raw_data=row_data['raw_data'],
                    source_row_id=row_data['source_row_id'],
                    description=row_data.get('description', ''),
                    location=row_data.get('location', ''),
                    status='PENDING',
                )
                created += 1
            except IntegrityError:
                # Duplicate — already ingested this row
                skipped += 1
            except Exception as e:
                errors.append({'error': str(e), 'row': str(row_data)})

        # Finalize the run
        run.status = 'COMPLETED' if not errors else ('PARTIAL' if created > 0 else 'FAILED')
        run.row_count = created
        run.error_count = len(errors)
        run.error_log = errors[:50]  # cap at 50 errors in log
        run.finished_at = timezone.now()
        run.save()

        data_source.last_ingested = timezone.now()
        data_source.save()

        return Response({
            'run_id': str(run.id),
            'status': run.status,
            'rows_created': created,
            'rows_skipped': skipped,
            'errors': len(errors),
            'error_log': errors[:10],
        }, status=201)


class IngestionRunListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        tenant = request.user.tenant_profile.tenant
        runs = IngestionRun.objects.filter(
            data_source__tenant=tenant
        ).select_related('data_source')[:50]
        return Response(IngestionRunSerializer(runs, many=True).data)
